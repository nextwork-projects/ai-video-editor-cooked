"""Contract tests for the callable project service and its in-memory adapters."""
if __name__ == "__main__":
    raise SystemExit("run this suite with: python3 -m unittest -v hosted.test_projects")

import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier, Event
from unittest.mock import patch

from .access import ELIGIBILITY_DENIED, InMemoryWaitlist, Principal, new_access
from .admission import GRANTED, PAID_ACCESS_PENDING, PAYMENT, PRODUCTION, GrantEvent, new_admission
from .entitlements import (
    MASTER_ALLOWANCE_EXHAUSTED, NO_POLICY_CONTEXT, NO_PROJECT_ALLOWED, PROGRAM,
    PROJECT_CAPACITY_REACHED, SCOPE_ACCOUNT, SCOPE_PROGRAM, EntitlementError, Entitlements,
    InMemoryMasterHistory, InMemoryPolicyStore, InMemoryUsageLedger, PolicyRecord,
    seed_early_access_defaults,
)
from .projects import (
    CREATED, DENIED, NO_COMMAND_CONTEXT, NO_IDENTITY_CONTEXT, REPLAYED, UNKNOWN_PROJECT,
    ClaimResult, InMemoryProjects, NewProject, Project, ProjectError, Projects,
)


NOW = datetime(2026, 11, 21, 12, tzinfo=timezone.utc)


class Clock:
    """A fixed, mutable instant for the clock a Projects service binds at composition."""

    def __init__(self, at=NOW):
        self.at = at

    def __call__(self):
        return self.at


class ProjectsTests(unittest.TestCase):
    def setUp(self):
        self.access = new_access(["creator@example.com", "other@example.com"])
        self.creator = self.sign_in("creator@example.com")
        self.other = self.sign_in("other@example.com")
        self.admission = new_admission(PRODUCTION, self.access.waitlist, self.access.accounts)
        self.grant(self.admission, self.creator)
        self.policies = InMemoryPolicyStore()
        self.default_policy = seed_early_access_defaults(self.policies)
        self.masters = InMemoryMasterHistory()
        self.store = InMemoryProjects(master_history=self.masters)
        self.entitlements = Entitlements(self.policies, self.store)
        self.clock = Clock()
        self.projects = Projects(self.store, self.admission, self.entitlements, clock=self.clock)

    def sign_in(self, address):
        link = self.access.request(address, timedelta(minutes=15), at=NOW)
        return self.access.verify(link.token, at=NOW)

    def grant(self, admission, principal):
        event_id = f"{admission.program}/{principal.account}"
        result = admission.accept(GrantEvent(event_id, PAYMENT, PRODUCTION, principal.account, NOW), at=NOW)
        self.assertEqual(result.outcome, GRANTED)

    def policy(self, version, capacity, allowance, *, at=NOW, program=PROGRAM, account=None):
        scope = SCOPE_PROGRAM if account is None else SCOPE_ACCOUNT
        subject = program if account is None else account
        return self.policies.add(PolicyRecord(version, scope, subject, capacity, allowance, at))

    def assert_denial(self, result, decision):
        self.assertFalse(decision.allowed)
        reason = decision.state if hasattr(decision, "state") else decision.reason
        self.assertEqual(result, ClaimResult(DENIED, reason=reason, guidance=decision.guidance))

    def assert_saved(self, projects, principal, expected):
        saved = projects.saved(principal)
        self.assertEqual(saved.state, "occupied" if expected else "empty")
        self.assertEqual(saved.projects, expected)
        self.assertEqual(saved.project_allowance.used, len(expected))
        for project in expected:
            self.assertEqual(projects.open(principal, project.id), project)
        return saved

    def unavailable(self, projects, principal, project_id):
        with self.assertRaises(ProjectError) as error:
            projects.open(principal, project_id)
        self.assertEqual(error.exception.reason, UNKNOWN_PROJECT)
        return str(error.exception)

    def test_first_claim_exact_replay_and_default_capacity(self):
        empty = self.assert_saved(self.projects, self.creator, ())
        self.assertEqual(empty.project_allowance.limit, 1)
        self.assertEqual(empty.project_allowance.remaining, 1)
        self.assertEqual(empty.master_allowance.limit, 1)
        self.assertEqual(empty.master_allowance.remaining, 1)

        first = self.projects.claim(self.creator, "  first\t")
        self.assertEqual(first.outcome, CREATED)
        self.assertIsNone(first.reason)
        self.assertIsNone(first.guidance)
        project = first.project
        self.assertRegex(project.id, r"^[0-9a-f]{32}$")
        self.assertNotEqual(project.id, self.creator.account)
        self.assertEqual(project.created_at, NOW)
        self.assertIs(project.created_at.tzinfo, timezone.utc)
        self.assertEqual((project.account, project.program, project.command),
                         (self.creator.account, PROGRAM, "  first\t"))
        self.assertEqual((project.stage, project.instructions, project.source, project.results),
                         ("setup", (), None, ()))
        self.assertEqual(self.projects.claim(self.creator, "  first\t"), ClaimResult(REPLAYED, project))

        saved = self.assert_saved(self.projects, self.creator, (project,))
        self.assertEqual(saved.project_allowance.reason, PROJECT_CAPACITY_REACHED)
        self.assertEqual(saved.master_allowance, empty.master_allowance)
        self.assert_denial(self.projects.claim(self.creator, "first"), saved.project_allowance)
        self.assertEqual(self.store.projects_held(self.creator.account, PROGRAM), 1)
        self.assertEqual(self.projects.saved(self.creator), saved)

    def test_higher_capacity_downgrade_and_zero_preserve_work_and_master_history(self):
        higher = self.policy("fixture:three", 3, 2)
        downgrade_at = NOW + timedelta(days=1)
        lower = self.policy("fixture:one", 1, 1, at=downgrade_at)
        zero_at = downgrade_at + timedelta(days=1)
        zero = self.policy("fixture:zero", 0, 1, at=zero_at)
        consumption = self.entitlements.usage.append_master_consumption(
            self.creator.account, at=NOW, reference="master-ref")

        created = []
        for command in ("a", " a ", "b"):
            result = self.projects.claim(self.creator, command)
            self.assertEqual(result.outcome, CREATED)
            self.assertEqual(result.project.created_at, NOW)
            created.append(result.project)
        expected = tuple(created)
        self.assertEqual(len({project.id for project in expected}), 3)
        saved = self.assert_saved(self.projects, self.creator, expected)
        self.assertEqual(saved.project_allowance.limit, 3)
        self.assertEqual(saved.master_allowance.remaining, 1)
        self.assertEqual(saved.project_allowance.policy_version, higher.version)
        self.assert_denial(self.projects.claim(self.creator, "fourth"), saved.project_allowance)

        self.clock.at = downgrade_at
        with patch.object(self.entitlements, "policy", wraps=self.entitlements.policy) as policy:
            saved = self.assert_saved(self.projects, self.creator, expected)
            policy.assert_called_once()
        self.assertEqual(saved.project_allowance.guidance,
                         "Delete 3 existing projects to free enough capacity, then create again.")
        self.assertEqual(saved.master_allowance.reason, MASTER_ALLOWANCE_EXHAUSTED)
        self.assertEqual(saved.project_allowance.policy_version, lower.version)
        self.assertEqual(saved.master_allowance.policy_version, lower.version)
        self.assert_denial(self.projects.claim(self.creator, "fourth"), saved.project_allowance)

        self.clock.at = zero_at
        saved = self.assert_saved(self.projects, self.creator, expected)
        self.assertEqual(saved.project_allowance.policy_version, zero.version)
        self.assertEqual(saved.project_allowance.guidance, NO_PROJECT_ALLOWED)
        self.assert_denial(self.projects.claim(self.creator, "fourth"), saved.project_allowance)
        for project in expected:
            self.assertEqual(self.projects.claim(self.creator, project.command),
                             ClaimResult(REPLAYED, project))
        self.assertEqual(self.store.projects_held(self.creator.account, PROGRAM), 3)
        self.assertEqual(self.masters.consumptions(self.creator.account), (consumption,))

    def test_owners_restore_work_without_admission_but_claims_and_replays_are_denied(self):
        project = Project("fixture-project", self.creator.account, PROGRAM, "seeded", NOW,
                          stage="cut", instructions=["Keep the intro tight."], source="source-ref",
                          results=["result-ref"])
        store = InMemoryProjects([project], master_history=self.masters)
        entitlements = Entitlements(self.policies, store)
        pending = new_admission(PRODUCTION, self.access.waitlist, self.access.accounts)
        lapsed = new_admission(PRODUCTION, InMemoryWaitlist([self.other.address]), self.access.accounts,
                               grants=self.admission.grants)
        for admission, reason in ((pending, PAID_ACCESS_PENDING), (lapsed, ELIGIBILITY_DENIED)):
            with self.subTest(reason=reason):
                application = Projects(store, admission, entitlements, clock=self.clock)
                denied = admission.evaluate(self.creator)
                self.assertEqual(denied.state, reason)
                for command in ("seeded", "new", "   "):
                    self.assert_denial(application.claim(self.creator, command), denied)
                self.assert_saved(application, self.creator, (project,))
                reopened = application.open(self.creator, project.id)
                self.assertEqual((reopened.stage, reopened.instructions, reopened.source, reopened.results),
                                 ("cut", ("Keep the intro tight.",), "source-ref", ("result-ref",)))
                self.assertEqual(store.projects_held(self.creator.account), 1)

    def test_accounts_and_programs_isolate_work_commands_and_grants(self):
        beta = "beta"
        beta_policy = self.policy("beta:fixture", 2, 2, program=beta)
        self.grant(self.admission, self.other)
        a = self.projects.claim(self.creator, "same")
        b = self.projects.claim(self.other, "same")
        self.assertEqual((a.outcome, b.outcome), (CREATED, CREATED))
        self.assertNotEqual(a.project.id, b.project.id)
        self.assert_saved(self.projects, self.creator, (a.project,))
        self.assert_saved(self.projects, self.other, (b.project,))
        absent = self.unavailable(self.projects, self.other, "missing-id")
        self.assertEqual(self.unavailable(self.projects, self.other, a.project.id), absent)

        admission = new_admission(PRODUCTION, self.access.waitlist, self.access.accounts,
                                  grants=self.admission.grants, program=beta)
        beta_resolver = Entitlements(self.policies, self.store, program=beta)
        projects = Projects(self.store, admission, beta_resolver, clock=self.clock)
        pending = admission.evaluate(self.creator)
        self.assertEqual(pending.state, PAID_ACCESS_PENDING)
        self.assert_denial(projects.claim(self.creator, "same"), pending)
        self.assertEqual(self.unavailable(projects, self.creator, a.project.id), absent)
        self.assert_saved(projects, self.creator, ())

        self.grant(admission, self.creator)
        c = projects.claim(self.creator, "same")
        self.assertEqual(c.outcome, CREATED)
        self.assertEqual(c.project.program, beta)
        self.assertNotEqual(c.project.id, a.project.id)
        self.assertEqual(self.unavailable(self.projects, self.creator, c.project.id), absent)
        self.assertEqual(self.store.projects_held(self.creator.account, beta), 1)
        self.assertEqual(self.store.projects_held(self.creator.account, PROGRAM), 1)
        self.assertEqual(beta_resolver.decide(self.creator.account, "project.create", at=NOW).used, 1)

        self.masters.append_master_consumption(self.creator.account, at=NOW)
        early_saved = self.assert_saved(self.projects, self.creator, (a.project,))
        beta_saved = self.assert_saved(projects, self.creator, (c.project,))
        self.assertEqual(early_saved.project_allowance.policy_version, self.default_policy.version)
        self.assertEqual(beta_saved.project_allowance.policy_version, beta_policy.version)
        self.assertEqual((early_saved.master_allowance.used, beta_saved.master_allowance.used), (1, 1))
        self.assertEqual((early_saved.master_allowance.remaining, beta_saved.master_allowance.remaining), (0, 1))

        override = self.policy("account:fixture", 0, 3, account=self.creator.account)
        for application, project in ((self.projects, a.project), (projects, c.project)):
            saved = self.assert_saved(application, self.creator, (project,))
            self.assertEqual(saved.project_allowance.policy_version, override.version)
            self.assertEqual(saved.project_allowance.guidance, NO_PROJECT_ALLOWED)
            self.assertEqual(saved.master_allowance.policy_version, override.version)
            self.assertEqual(saved.master_allowance.remaining, 2)

    def test_bad_identity_blank_command_and_missing_policy(self):
        invalid = (None, "creator", Principal("unknown", self.creator.address, "session", NOW),
                   Principal(self.creator.account, self.other.address, "session", NOW))
        for principal in invalid:
            for operation, args in ((self.projects.claim, ("new",)), (self.projects.saved, ()),
                                    (self.projects.open, ("missing",))):
                with self.subTest(principal=principal, operation=operation.__name__):
                    with self.assertRaises(ProjectError) as error:
                        operation(principal, *args)
                    self.assertEqual(error.exception.reason, NO_IDENTITY_CONTEXT)
        for command in (None, "", " \t\n", 7):
            with self.assertRaises(ProjectError) as error:
                self.projects.claim(self.creator, command)
            self.assertEqual(error.exception.reason, NO_COMMAND_CONTEXT)
        self.assert_saved(self.projects, self.creator, ())

        self.clock.at = NOW.replace(tzinfo=None)
        default_zone = self.projects.claim(self.creator, "valid").project
        self.assertIs(default_zone.created_at.tzinfo, timezone.utc)
        self.assertEqual(default_zone.created_at, NOW)
        self.clock.at = NOW

        self.policy("fixture:two", 2, 1)
        offset = timezone(timedelta(hours=2))
        self.clock.at = NOW.astimezone(offset)
        project = self.projects.claim(self.creator, "offset").project
        self.assertIs(project.created_at.tzinfo, timezone.utc)
        self.assertEqual(project.created_at, NOW)
        self.clock.at = NOW

        application = Projects(self.store, self.admission,
                               Entitlements(InMemoryPolicyStore(), self.store), clock=self.clock)
        for operation, args in ((application.claim, ("new",)), (application.saved, ())):
            with self.assertRaises(EntitlementError) as error:
                operation(self.creator, *args)
            self.assertEqual(error.exception.reason, NO_POLICY_CONTEXT)
        self.assertEqual(application.open(self.creator, project.id), project)
        self.assertEqual(application.claim(self.creator, "offset"), ClaimResult(REPLAYED, project))
        self.assert_saved(self.projects, self.creator, (default_zone, project))

    def test_resolver_requires_storage_identity_and_fixture_counts_are_scoped(self):
        fixture_usage = InMemoryUsageLedger()
        with self.assertRaisesRegex(ValueError, "use the project store"):
            Projects(self.store, self.admission, Entitlements(self.policies, fixture_usage))
        wrong_scope = Entitlements(self.policies, self.store, program="beta")
        with self.assertRaisesRegex(ValueError, "match the admission program"):
            Projects(self.store, self.admission, wrong_scope)
        draft = NewProject(self.creator.account, PROGRAM, "wrong-scope")
        with self.assertRaisesRegex(ValueError, "match the admission program"):
            self.store.create_if_allowed(draft, wrong_scope, NOW)
        for program in (PROGRAM, None):
            with self.assertRaises(EntitlementError) as error:
                wrong_scope.decide(self.creator.account, "project.create", program=program, at=NOW)
            self.assertEqual(error.exception.reason, NO_POLICY_CONTEXT)
        self.assert_saved(self.projects, self.creator, ())
        self.assertFalse(hasattr(self.store, "claim_project"))
        self.assertFalse(hasattr(self.store, "release_project"))
        fixture_usage.claim_project(self.creator.account, "beta")
        fixture_usage.append_master_consumption(self.creator.account, at=NOW)
        self.assertEqual(fixture_usage.projects_held(self.creator.account, PROGRAM), 0)
        self.assertEqual(fixture_usage.projects_held(self.creator.account, "beta"), 1)
        fixture_usage.release_project(self.creator.account, "beta")
        self.assertEqual(fixture_usage.projects_held(self.creator.account, "beta"), 0)
        self.assertEqual(fixture_usage.masters_consumed(self.creator.account), 1)

    def test_failure_after_candidate_preparation_publishes_nothing(self):
        self.policy("fixture:two", 2, 1)
        existing = self.projects.claim(self.creator, "existing").project
        candidate = "unpublished-id"
        with patch("hosted.projects.secrets.token_hex", return_value=candidate), \
                patch("hosted.projects.ClaimResult", side_effect=RuntimeError("before publication")):
            with self.assertRaisesRegex(RuntimeError, "before publication"):
                self.projects.claim(self.creator, "retry")
        self.unavailable(self.projects, self.creator, candidate)
        self.assert_saved(self.projects, self.creator, (existing,))
        self.assertEqual(self.store.projects_held(self.creator.account), 1)
        retry = self.projects.claim(self.creator, "retry")
        self.assertEqual(retry.outcome, CREATED)
        self.assert_saved(self.projects, self.creator, (existing, retry.project))

    def test_project_id_collision_preserves_the_existing_record(self):
        self.policy("fixture:two", 2, 1)
        existing = self.projects.claim(self.creator, "first").project
        with patch("hosted.projects.secrets.token_hex", return_value=existing.id):
            with self.assertRaisesRegex(ValueError, "duplicate project id"):
                self.projects.claim(self.creator, "next")
        saved = self.assert_saved(self.projects, self.creator, (existing,))
        self.assertEqual(saved.project_allowance.remaining, 1)
        self.assertEqual(self.projects.claim(self.creator, "next").outcome, CREATED)

    def test_project_records_and_claims_use_canonical_program_names(self):
        with self.assertRaises(AttributeError):
            self.admission.program = "beta"
        padded_program = f" {PROGRAM} "
        draft = NewProject(self.creator.account, padded_program, "same")
        created = self.store.create_if_allowed(draft, self.entitlements, NOW)
        self.assertEqual(created.outcome, CREATED)
        self.assertEqual(created.project.program, PROGRAM)
        self.assertEqual(self.store.projects_held(self.creator.account, padded_program), 1)
        resolver = Entitlements(self.policies, self.store, program=PROGRAM)
        self.assertEqual(self.store.saved(self.creator.account, padded_program, NOW, resolver).projects,
                         (created.project,))
        self.assert_saved(self.projects, self.creator, (created.project,))
        self.assertEqual(self.projects.claim(self.creator, "same"), ClaimResult(REPLAYED, created.project))
        self.assertEqual(self.projects.claim(self.creator, "second").reason, PROJECT_CAPACITY_REACHED)

        seeded = Project("seeded", self.other.account, padded_program, "same", NOW)
        self.assertEqual(InMemoryProjects([seeded]).by_id(self.other.account, PROGRAM, seeded.id), seeded)

    def test_concurrent_claims_and_saved_use_the_same_lock(self):
        for command in ("shared", "different", None):
            with self.subTest(command=command):
                store = InMemoryProjects()
                application = Projects(store, self.admission, Entitlements(self.policies, store),
                                       clock=self.clock)
                candidate_pending, release, waiting = Event(), Event(), Event()
                lock = store._lock

                class ObservedLock:
                    def __enter__(self):
                        if not lock.acquire(blocking=False):
                            waiting.set()
                            lock.acquire()

                    def __exit__(self, *exc):
                        lock.release()

                store._lock = ObservedLock()

                def prepare_id(size):
                    candidate_pending.set()
                    if not release.wait(timeout=5):
                        raise RuntimeError("test did not release the first claim")
                    return "winning-id"

                with patch("hosted.projects.secrets.token_hex", side_effect=prepare_id), \
                        ThreadPoolExecutor(max_workers=2) as pool:
                    first = pool.submit(application.claim, self.creator, "shared")
                    try:
                        self.assertTrue(candidate_pending.wait(timeout=5))
                        if command is None:
                            contender = pool.submit(application.saved, self.creator)
                        else:
                            contender = pool.submit(application.claim, self.creator, command)
                        self.assertTrue(waiting.wait(timeout=5))
                    finally:
                        release.set()
                    winner = first.result(timeout=5)
                    competing = contender.result(timeout=5)
                self.assertEqual(winner.outcome, CREATED)
                saved = self.assert_saved(application, self.creator, (winner.project,))
                self.assertEqual(store.projects_held(self.creator.account), 1)
                if command is None:
                    self.assertEqual(competing, saved)
                elif command == "shared":
                    self.assertEqual(competing, ClaimResult(REPLAYED, winner.project))
                else:
                    self.assert_denial(competing, saved.project_allowance)

    def test_many_distinct_concurrent_claims_stop_at_effective_capacity(self):
        self.policy("fixture:three", 3, 1)
        start = Barrier(8, timeout=5)

        def claim(index):
            start.wait()
            return self.projects.claim(self.creator, f"cmd-{index}")

        with ThreadPoolExecutor(max_workers=8) as pool:
            results = tuple(pool.map(claim, range(8), timeout=10))
        created = {result.project for result in results if result.outcome == CREATED}
        self.assertEqual(len(created), 3)
        self.assertEqual(self.store.projects_held(self.creator.account), 3)
        saved = self.projects.saved(self.creator)
        self.assertEqual(set(saved.projects), created)
        for result in results:
            if result.outcome == CREATED:
                self.assertEqual(self.projects.open(self.creator, result.project.id), result.project)
            else:
                self.assert_denial(result, saved.project_allowance)

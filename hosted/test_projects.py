"""Contract tests for the callable project service and its in-memory adapters."""
if __name__ == "__main__":
    raise SystemExit("run this suite with: python3 -m unittest -v hosted.test_projects")

import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from threading import Barrier, Event
from unittest.mock import patch

from hosted.access import ELIGIBILITY_DENIED, InMemoryWaitlist, Principal, new_access
from hosted.admission import GRANTED, PAID_ACCESS_PENDING, PAYMENT, PRODUCTION, GrantEvent, new_admission
from hosted.entitlements import (
    MASTER_ALLOWANCE_EXHAUSTED, NO_POLICY_CONTEXT, NO_PROJECT_ALLOWED, PROGRAM,
    PROJECT_CAPACITY_REACHED, SCOPE_ACCOUNT, SCOPE_PROGRAM, EntitlementError, Entitlements,
    InMemoryMasterHistory, InMemoryPolicyStore, InMemoryUsageLedger, PolicyRecord,
    seed_early_access_defaults,
)
from hosted.projects import (
    CONFIRMATION_REQUIRED, CREATED, DELETED, DELETE_UNAVAILABLE, DENIED,
    NO_COMMAND_CONTEXT, NO_IDENTITY_CONTEXT, REPLAYED,
    STALE_CONFIRMATION, UNKNOWN_PROJECT,
    ClaimResult, DeleteConfirmation, DeleteResult, InMemoryProjects, NewProject, Project,
    ProjectError, Projects, Tombstone,
)


NOW = datetime(2026, 11, 21, 12, tzinfo=timezone.utc)


class Clock:
    """A fixed, mutable instant for the clock a Projects service binds at composition."""

    def __init__(self, at=NOW):
        self.at = at

    def __call__(self):
        return self.at


class UsagePublisher:
    """A trusted publication stand-in: appends a master consumption only while its project publishes.

    The fence spans the live-record check and the append, so deletion cannot slip between them.
    This is a test publisher, not the render pipeline or its eventual publication transaction.
    """

    def __init__(self, store, account, program, project_id):
        self.store, self.account, self.program, self.project_id = store, account, program, project_id

    def publish(self, at, before_commit=None):
        with self.store.publication_fence(self.account, self.program, self.project_id) as project:
            if project is None:
                return False
            if before_commit is not None:
                before_commit(project)
                if self.store.by_id(self.account, self.program, self.project_id) is None:
                    return False
            self.store.append_master_consumption(self.account, at=at, reference="published")
            return True


def observe_contention(store):
    """Signal a real contending acquisition while preserving the store's re-entrant lock."""
    lock, waiting = store._lock, Event()

    class ObservedLock:
        def __enter__(self):
            if not lock.acquire(blocking=False):
                waiting.set()
                lock.acquire()

        def __exit__(self, *exc):
            lock.release()

    store._lock = ObservedLock()
    return waiting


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
                                    (self.projects.open, ("missing",)),
                                    (self.projects.delete_confirmation, ("missing",)),
                                    (self.projects.delete_project, ("missing",))):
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

    def test_delete_confirmation_previews_effects_and_dismissal_changes_nothing(self):
        project = self.projects.claim(self.creator, "preview").project
        before = self.assert_saved(self.projects, self.creator, (project,))
        confirmation = self.projects.delete_confirmation(self.creator, project.id)
        self.assertEqual((confirmation.account, confirmation.program, confirmation.project_id),
                         (self.creator.account, PROGRAM, project.id))
        self.assertTrue(confirmation.contents)
        self.assertEqual(confirmation.project, project)
        self.assertEqual(confirmation.project.id, confirmation.project_id)
        self.assertTrue(confirmation.token)
        for effect in ("footage", "results", "usage", "styles", "unchanged"):
            self.assertIn(effect, confirmation.message)
        # Dismissal changes nothing: the same saved records and capacity come back.
        self.assertEqual(self.assert_saved(self.projects, self.creator, (project,)), before)
        self.assertEqual(self.projects.open(self.creator, project.id), project)
        for caller, project_id in ((self.other, project.id), (self.creator, "missing")):
            with self.assertRaises(ProjectError) as error:
                self.projects.delete_confirmation(caller, project_id)
            self.assertEqual(error.exception.reason, UNKNOWN_PROJECT)

    def test_confirmed_deletion_releases_capacity_and_preserves_usage_and_history(self):
        project = self.projects.claim(self.creator, "gone").project
        consumption = self.masters.append_master_consumption(self.creator.account, at=NOW,
                                                             reference="master-1")
        before = self.assert_saved(self.projects, self.creator, (project,))
        self.assertEqual(before.project_allowance.remaining, 0)
        confirmation = self.projects.delete_confirmation(self.creator, project.id)

        result = self.projects.delete_project(self.creator, confirmation)
        self.assertEqual(result, DeleteResult(DELETED))
        self.assertIsNone(result.reason)
        self.assertIsNone(result.guidance)

        saved = self.assert_saved(self.projects, self.creator, ())
        self.assertEqual(saved.project_allowance.used, 0)
        self.assertEqual(saved.master_allowance, before.master_allowance)
        self.assertEqual(self.masters.consumptions(self.creator.account), (consumption,))
        self.assertEqual(self.store.projects_held(self.creator.account), 0)
        self.unavailable(self.projects, self.creator, project.id)

        # The same confirmed retry has a stable outcome.
        self.assertEqual(self.projects.delete_project(self.creator, confirmation), DeleteResult(DELETED))
        tombstone = self.store._records[project.id]
        self.assertIsInstance(tombstone, Tombstone)
        self.assertEqual(set(vars(tombstone)),
                         {"id", "account", "program", "command", "deleted_at", "confirmation_token"})

        # The freed capacity resolves for a fresh create; the retired command never replaces.
        replacement = self.projects.claim(self.creator, "replacement")
        self.assertEqual(replacement.outcome, CREATED)
        self.assertNotEqual(replacement.project.id, project.id)
        self.assertEqual(self.projects.claim(self.creator, "replacement"),
                         ClaimResult(REPLAYED, replacement.project))
        retired = self.projects.claim(self.creator, "gone")
        self.assertEqual(retired.outcome, DELETED)
        self.assertIsNone(retired.project)
        self.assertIsNotNone(retired.guidance)

    def test_retired_commands_never_silently_replace(self):
        project = self.projects.claim(self.creator, "retired").project
        confirmation = self.projects.delete_confirmation(self.creator, project.id)
        self.assertEqual(self.projects.delete_project(self.creator, confirmation), DeleteResult(DELETED))
        self.assert_saved(self.projects, self.creator, ())

        # A retried create for the retired record is refused; it never creates a replacement.
        result = self.projects.claim(self.creator, "retired")
        self.assertEqual(result.outcome, DELETED)
        self.assertIsNone(result.project)
        self.assertIsNotNone(result.guidance)
        self.assertEqual(self.store.projects_held(self.creator.account), 0)

        # A retired id is never reused: minting it over the tombstone is a hard collision.
        with patch("hosted.projects.secrets.token_hex", return_value=project.id):
            with self.assertRaisesRegex(ValueError, "duplicate project id"):
                self.projects.claim(self.creator, "new-command")

        # A fresh command still creates new work with the freed capacity.
        created = self.projects.claim(self.creator, "new-command")
        self.assertEqual(created.outcome, CREATED)
        self.assertNotEqual(created.project.id, project.id)

    def test_retired_command_is_isolated_from_other_accounts_and_programs(self):
        command = "shared-command"
        project = self.projects.claim(self.creator, command).project
        confirmation = self.projects.delete_confirmation(self.creator, project.id)
        self.assertEqual(self.projects.delete_project(self.creator, confirmation), DeleteResult(DELETED))
        self.grant(self.admission, self.other)
        self.policy("beta:one", 1, 1, program="beta")
        beta_admission = new_admission(PRODUCTION, self.access.waitlist, self.access.accounts,
                                       grants=self.admission.grants, program="beta")
        self.grant(beta_admission, self.creator)
        beta = Projects(self.store, beta_admission, Entitlements(self.policies, self.store, program="beta"),
                        clock=self.clock)
        for service, principal in ((self.projects, self.other), (beta, self.creator)):
            with self.subTest(account=principal.account, program=service._admission.program):
                created = service.claim(principal, command)
                self.assertEqual(created.outcome, CREATED)
                self.assertNotEqual(created.project.id, project.id)
                self.assertEqual(service.claim(principal, command), ClaimResult(REPLAYED, created.project))
                self.assert_saved(service, principal, (created.project,))
                self.assertEqual(self.projects.claim(self.creator, command).outcome, DELETED)
        self.assert_saved(self.projects, self.creator, ())
        self.assertEqual(self.masters.consumptions(self.creator.account), ())
        self.assertEqual(self.masters.consumptions(self.other.account), ())

    def test_deletion_refusals_preserve_state_and_allow_recovery(self):
        project = self.projects.claim(self.creator, "stale").project
        confirmation = self.projects.delete_confirmation(self.creator, project.id)
        saved = self.assert_saved(self.projects, self.creator, (project,))

        # A confirmation goes stale when the displayed contents change after the preview.
        self.assertIsNotNone(self.store.attach_source_if_empty(self.creator.account, PROGRAM,
                                                               project.id, "raw_attached"))
        attached = self.projects.saved(self.creator)
        self.assertEqual(attached.projects[0].source, "raw_attached")
        result = self.projects.delete_project(self.creator, confirmation)
        self.assertEqual(result.outcome, STALE_CONFIRMATION)
        self.assertEqual(result.reason, STALE_CONFIRMATION)
        self.assertIsNotNone(result.guidance)
        self.assertEqual(self.projects.saved(self.creator), attached)
        self.assertEqual(self.store.projects_held(self.creator.account), 1)

        # Recovery: a fresh confirmation of the changed project commits the deletion.
        fresh = self.projects.delete_confirmation(self.creator, project.id)
        self.assertEqual(self.projects.delete_project(self.creator, fresh), DeleteResult(DELETED))
        self.assert_saved(self.projects, self.creator, ())

        # Foreign, missing and wrong-scope deletions are generically unavailable and preserve state.
        project2 = self.projects.claim(self.creator, "second").project
        confirmation2 = self.projects.delete_confirmation(self.creator, project2.id)
        with self.assertRaises(ProjectError) as foreign:
            self.projects.delete_project(self.other, confirmation2)
        self.assertEqual(foreign.exception.reason, UNKNOWN_PROJECT)
        with self.assertRaises(ProjectError) as missing:
            self.projects.delete_project(self.creator, DeleteConfirmation(
                self.creator.account, PROGRAM, "missing", "digest", "message"))
        self.assertEqual(missing.exception.reason, UNKNOWN_PROJECT)
        with self.assertRaises(ProjectError) as wrong_scope:
            self.projects.delete_project(self.creator, DeleteConfirmation(
                self.creator.account, "beta", project2.id, "digest", "message"))
        self.assertEqual(wrong_scope.exception.reason, UNKNOWN_PROJECT)
        required = self.projects.delete_project(self.creator, project2.id)
        self.assertEqual(required.reason, CONFIRMATION_REQUIRED)
        self.assertTrue(required.guidance)
        # A hand-built confirmation that digests nothing live is stale, not a deletion.
        stale = self.projects.delete_project(self.creator, DeleteConfirmation(
            self.creator.account, PROGRAM, project2.id, "wrong-digest", "message"))
        self.assertEqual(stale.outcome, STALE_CONFIRMATION)
        self.assert_saved(self.projects, self.creator, (project2,))

    def test_clock_failure_before_commit_preserves_the_record(self):
        project = self.projects.claim(self.creator, "fault").project
        confirmation = self.projects.delete_confirmation(self.creator, project.id)
        saved = self.assert_saved(self.projects, self.creator, (project,))
        with patch.object(self.projects, "_clock", side_effect=OSError("clock failed")):
            result = self.projects.delete_project(self.creator, confirmation)
            self.assertEqual(result.reason, DELETE_UNAVAILABLE)
            self.assertIn("retry", result.guidance)
        self.assertEqual(self.assert_saved(self.projects, self.creator, (project,)), saved)
        self.assertEqual(self.projects.delete_project(self.creator, confirmation), DeleteResult(DELETED))

    def test_exact_committed_delete_retry_does_not_need_a_clock(self):
        project = self.projects.claim(self.creator, "clockless-retry").project
        confirmation = self.projects.delete_confirmation(self.creator, project.id)
        self.assertEqual(self.projects.delete_project(self.creator, confirmation), DeleteResult(DELETED))
        tombstone = self.store._records[project.id]
        replacement = self.projects.claim(self.creator, "replacement").project
        before = self.store.snapshot(self.creator.account)
        with patch.object(self.projects, "_clock", side_effect=OSError("clock failed")) as clock:
            self.assertEqual(self.projects.delete_project(self.creator, confirmation), DeleteResult(DELETED))
            clock.assert_not_called()
        self.assertIs(self.store._records[project.id], tombstone)
        self.assert_saved(self.projects, self.creator, (replacement,))
        self.assertEqual(self.store.snapshot(self.creator.account), before)

    def test_concurrent_delete_retries_have_one_stable_outcome(self):
        project = self.projects.claim(self.creator, "concurrent").project
        confirmation = self.projects.delete_confirmation(self.creator, project.id)
        pending, release = Event(), Event()
        waiting = observe_contention(self.store)
        publications = []

        class ObservedRecords(dict):
            def __setitem__(self, key, value):
                if isinstance(value, Tombstone):
                    pending.set()
                    if not release.wait(timeout=5):
                        raise RuntimeError("test did not release deletion publication")
                    publications.append(key)
                super().__setitem__(key, value)

        self.store._records = ObservedRecords(self.store._records)
        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(self.projects.delete_project, self.creator, confirmation)
            try:
                self.assertTrue(pending.wait(timeout=5))
                second = pool.submit(self.projects.delete_project, self.creator, confirmation)
                self.assertTrue(waiting.wait(timeout=5))
            finally:
                release.set()
            self.assertEqual((first.result(timeout=5), second.result(timeout=5)),
                             (DeleteResult(DELETED), DeleteResult(DELETED)))
        self.assertEqual(publications, [project.id])
        self.assertIsInstance(self.store._records[project.id], Tombstone)
        self.assert_saved(self.projects, self.creator, ())

    def test_publication_fence_and_committed_usage_survive_deletion(self):
        project = self.projects.claim(self.creator, "fenced").project
        publisher = UsagePublisher(self.store, self.creator.account, PROGRAM, project.id)
        confirmation = self.projects.delete_confirmation(self.creator, project.id)

        # A publication that commits before deletion keeps its recorded consumption.
        self.assertTrue(publisher.publish(NOW))
        self.assertEqual(self.masters.masters_consumed(self.creator.account), 1)
        self.assertEqual(self.projects.delete_project(self.creator, confirmation), DeleteResult(DELETED))
        self.assertEqual(self.masters.masters_consumed(self.creator.account), 1)

        # A later publication attempt cannot publish or consume after deletion.
        self.assertFalse(publisher.publish(NOW + timedelta(days=1)))
        self.assertEqual(self.masters.masters_consumed(self.creator.account), 1)
        self.assertIsNone(self.store.by_id(self.creator.account, PROGRAM, project.id))
        self.assertIsNone(self.store.attach_source_if_empty(self.creator.account, PROGRAM, project.id,
                                                            "raw_late"))

        # A deletion of another project also fences publication while leaving usage intact.
        other = self.projects.claim(self.creator, "fenced-2").project
        other_confirmation = self.projects.delete_confirmation(self.creator, other.id)
        self.assertEqual(self.projects.delete_project(self.creator, other_confirmation), DeleteResult(DELETED))
        consumed = self.masters.masters_consumed(self.creator.account)
        self.assertFalse(UsagePublisher(self.store, self.creator.account, PROGRAM, other.id).publish(NOW))
        self.assertEqual(self.masters.masters_consumed(self.creator.account), consumed)

    def test_live_publication_fence_refuses_wrong_account_and_program(self):
        project = self.projects.claim(self.creator, "live-scoped-publication").project
        accounts = (self.creator.account, self.other.account)
        for account in accounts:
            self.masters.append_master_consumption(account, at=NOW, reference="existing")
        histories = {account: self.masters.consumptions(account) for account in accounts}
        with patch.object(self.store, "append_master_consumption", wraps=self.store.append_master_consumption) as append:
            for account, program in ((self.other.account, PROGRAM), (self.creator.account, "beta")):
                with self.subTest(account=account, program=program):
                    self.assertFalse(UsagePublisher(self.store, account, program, project.id).publish(NOW))
            append.assert_not_called()
        self.assertEqual({account: self.masters.consumptions(account) for account in accounts}, histories)
        self.assert_saved(self.projects, self.creator, (project,))

    def test_reentrant_delete_during_publisher_callback_cannot_consume(self):
        project = self.projects.claim(self.creator, "reentrant-publication").project
        confirmation = self.projects.delete_confirmation(self.creator, project.id)
        publisher = UsagePublisher(self.store, self.creator.account, PROGRAM, project.id)
        before = self.masters.consumptions(self.creator.account)
        replacement = []

        def retire(current):
            self.assertEqual(current, project)
            self.assertEqual(self.projects.delete_project(self.creator, confirmation), DeleteResult(DELETED))
            replacement.append(self.projects.claim(self.creator, "replacement").project)

        self.assertFalse(publisher.publish(NOW, retire))
        self.assertIsNotNone(replacement[0])
        self.assert_saved(self.projects, self.creator, tuple(replacement))
        self.unavailable(self.projects, self.creator, project.id)
        self.assertEqual(self.masters.consumptions(self.creator.account), before)

    def test_owner_can_confirm_and_delete_after_admission_lapses(self):
        project = self.projects.claim(self.creator, "owner-control").project
        pending = new_admission(PRODUCTION, self.access.waitlist, self.access.accounts)
        lapsed = new_admission(PRODUCTION, InMemoryWaitlist([]), self.access.accounts,
                               grants=self.admission.grants)
        for admission in (pending, lapsed):
            with self.subTest(state=admission.evaluate(self.creator).state):
                store = InMemoryProjects([project], master_history=self.masters)
                service = Projects(store, admission, Entitlements(self.policies, store), clock=self.clock)
                self.assert_saved(service, self.creator, (project,))
                confirmation = service.delete_confirmation(self.creator, project.id)
                self.assertEqual(service.delete_project(self.creator, confirmation), DeleteResult(DELETED))
                self.assertEqual(service.delete_project(self.creator, confirmation), DeleteResult(DELETED))
                self.assert_saved(service, self.creator, ())
                self.assertEqual(service.claim(self.creator, "replacement").outcome, DENIED)

    def test_confirmation_displays_work_and_binds_all_displayed_fields(self):
        original = Project("working", self.creator.account, PROGRAM, "seeded", NOW,
                           stage="cut", instructions=("instruction",), source="source", results=("result",))
        store = InMemoryProjects([original], master_history=self.masters)
        service = Projects(store, self.admission, Entitlements(self.policies, store), clock=self.clock)
        confirmation = service.delete_confirmation(self.creator, original.id)
        self.assertEqual(confirmation.project, original)
        for changes in ({"stage": "preview"}, {"instructions": ("changed",)}, {"source": "changed"},
                        {"results": ("changed",)}):
            with self.subTest(changes=changes):
                current = replace(original, **changes)
                # Fixture writer stands in for later stories' metadata publication.
                with store.publication_fence(original.account, PROGRAM, original.id):
                    store._records[original.id] = current
                result = service.delete_project(self.creator, confirmation)
                self.assertEqual(result.reason, STALE_CONFIRMATION)
                self.assert_saved(service, self.creator, (current,))
        self.assertEqual(self.masters.consumptions(self.creator.account), ())

    def test_confirmation_cannot_be_rebound_to_another_project_or_updated_contents(self):
        self.policy("two-projects", 2, 1)
        first = self.projects.claim(self.creator, "first").project
        second = self.projects.claim(self.creator, "second").project
        first_confirmation = self.projects.delete_confirmation(self.creator, first.id)
        second_confirmation = self.projects.delete_confirmation(self.creator, second.id)
        rebound = replace(first_confirmation, project_id=second.id, project=second,
                          contents=second_confirmation.contents)
        self.assertEqual(self.projects.delete_project(self.creator, rebound).reason, STALE_CONFIRMATION)
        self.assert_saved(self.projects, self.creator, (first, second))

        updated = self.store.attach_source_if_empty(self.creator.account, PROGRAM, first.id, "new-source")
        fresh = self.projects.delete_confirmation(self.creator, first.id)
        forged_update = replace(first_confirmation, project=updated, contents=fresh.contents)
        for forged in (forged_update, replace(fresh, token="unsigned"),
                       replace(fresh, token="nonce.\u2603"), replace(fresh, message="no effects")):
            self.assertEqual(self.projects.delete_project(self.creator, forged).reason, STALE_CONFIRMATION)
            self.assert_saved(self.projects, self.creator, (updated, second))
        self.assertEqual(self.projects.delete_project(self.creator, fresh), DeleteResult(DELETED))
        self.assert_saved(self.projects, self.creator, (second,))

    def test_only_the_committed_confirmation_replays_against_a_tombstone(self):
        project = self.projects.claim(self.creator, "confirmation-replay").project
        first = self.projects.delete_confirmation(self.creator, project.id)
        second = self.projects.delete_confirmation(self.creator, project.id)
        self.assertNotEqual(first.token, second.token)
        self.assertEqual(self.projects.delete_project(self.creator, first), DeleteResult(DELETED))
        self.assertEqual(self.projects.delete_project(self.creator, first), DeleteResult(DELETED))
        for principal, confirmation in ((self.creator, second), (self.other, first),
                                        (self.creator, replace(first, program="beta"))):
            with self.assertRaises(ProjectError) as error:
                self.projects.delete_project(principal, confirmation)
            self.assertEqual(error.exception.reason, UNKNOWN_PROJECT)
        self.assert_saved(self.projects, self.creator, ())

    def test_delete_faults_before_publication_preserve_work_usage_and_retry(self):
        project = self.projects.claim(self.creator, "faults").project
        confirmation = self.projects.delete_confirmation(self.creator, project.id)
        event = self.masters.append_master_consumption(self.creator.account, at=NOW, reference="kept")
        saved = self.assert_saved(self.projects, self.creator, (project,))
        with patch.object(self.store, "delete_confirmation", side_effect=OSError("private store detail")):
            with self.assertRaises(ProjectError) as error:
                self.projects.delete_confirmation(self.creator, project.id)
            self.assertEqual(error.exception.reason, DELETE_UNAVAILABLE)
            self.assertIn("retry", error.exception.message)
            self.assertNotIn("private store detail", error.exception.message)
        self.assertEqual(self.assert_saved(self.projects, self.creator, (project,)), saved)

        def fail_success_result(outcome, **kwargs):
            if outcome == DELETED:
                raise OSError("result preparation failed")
            return DeleteResult(outcome, **kwargs)

        class FailingRecords(dict):
            def __setitem__(self, key, value):
                raise OSError("store failed before publication")

        faults = (patch.object(Tombstone, "__post_init__", side_effect=OSError("prepare failed")),
                  patch("hosted.projects.DeleteResult", side_effect=fail_success_result),
                  patch.object(self.store, "_records", FailingRecords(self.store._records)))
        for fault in faults:
            with fault:
                result = self.projects.delete_project(self.creator, confirmation)
                self.assertEqual(result.reason, DELETE_UNAVAILABLE)
                self.assertIn("Saved work", result.guidance)
                self.assertEqual(self.assert_saved(self.projects, self.creator, (project,)), saved)
                self.assertEqual(self.masters.consumptions(self.creator.account), (event,))
        self.assertEqual(self.projects.delete_project(self.creator, confirmation), DeleteResult(DELETED))

    def test_identity_store_failure_has_delete_recovery_without_mutation(self):
        project = self.projects.claim(self.creator, "identity-failure").project
        confirmation = self.projects.delete_confirmation(self.creator, project.id)
        self.masters.append_master_consumption(self.creator.account, at=NOW, reference="kept")
        saved = self.projects.saved(self.creator)
        before = self.store.snapshot(self.creator.account)
        with patch.object(self.admission.accounts, "by_id", side_effect=OSError("private identity detail")), \
                patch.object(self.projects, "_clock") as clock:
            with self.assertRaises(ProjectError) as error:
                self.projects.delete_confirmation(self.creator, project.id)
            self.assertEqual(error.exception.reason, DELETE_UNAVAILABLE)
            self.assertIn("retry", error.exception.message)
            self.assertNotIn("private identity detail", error.exception.message)
            result = self.projects.delete_project(self.creator, confirmation)
            self.assertEqual(result.reason, DELETE_UNAVAILABLE)
            self.assertIn("retry", result.guidance)
            self.assertNotIn("private identity detail", result.guidance)
            clock.assert_not_called()
        self.assertEqual(self.projects.saved(self.creator), saved)
        self.assertEqual(self.projects.open(self.creator, project.id), project)
        self.assertEqual(self.store.snapshot(self.creator.account), before)

    def test_lost_postcommit_reply_does_not_report_preserved_capacity_and_retries_stably(self):
        project = self.projects.claim(self.creator, "lost-reply").project
        confirmation = self.projects.delete_confirmation(self.creator, project.id)
        delete = self.store.delete_project

        def commit_then_fail(*args):
            delete(*args)
            raise OSError("reply lost after commit")

        with patch.object(self.store, "delete_project", side_effect=commit_then_fail):
            result = self.projects.delete_project(self.creator, confirmation)
        self.assertEqual(result.outcome, DELETE_UNAVAILABLE)
        self.assertIn("check the project", result.guidance)
        self.assert_saved(self.projects, self.creator, ())
        replacement = self.projects.claim(self.creator, "replacement").project
        self.assertEqual(self.projects.delete_project(self.creator, confirmation), DeleteResult(DELETED))
        self.assert_saved(self.projects, self.creator, (replacement,))

    def test_fresh_claim_after_delete_resolves_the_effective_capacity(self):
        project = self.projects.claim(self.creator, "policy").project
        confirmation = self.projects.delete_confirmation(self.creator, project.id)
        self.policy("zero-now", 0, 3)
        before = self.projects.saved(self.creator)
        self.assertEqual(self.projects.delete_project(self.creator, confirmation), DeleteResult(DELETED))
        saved = self.assert_saved(self.projects, self.creator, ())
        self.assertEqual(saved.master_allowance, before.master_allowance)
        self.assert_denial(self.projects.claim(self.creator, "fresh"), saved.project_allowance)

    def test_delete_and_replacement_claim_serialize_tombstone_and_slot_release(self):
        project = self.projects.claim(self.creator, "old-command").project
        confirmation = self.projects.delete_confirmation(self.creator, project.id)
        pending, release = Event(), Event()
        waiting = observe_contention(self.store)

        result_type = DeleteResult

        def prepare_result(outcome, **kwargs):
            if outcome == DELETED:
                pending.set()
                if not release.wait(timeout=5):
                    raise RuntimeError("test did not release deletion")
            return result_type(outcome, **kwargs)

        with patch("hosted.projects.DeleteResult", side_effect=prepare_result), \
                ThreadPoolExecutor(max_workers=2) as pool:
            deletion = pool.submit(self.projects.delete_project, self.creator, confirmation)
            try:
                self.assertTrue(pending.wait(timeout=5))
                claim = pool.submit(self.projects.claim, self.creator, "fresh-command")
                self.assertTrue(waiting.wait(timeout=5))
            finally:
                release.set()
            self.assertEqual(deletion.result(timeout=5), DeleteResult(DELETED))
            replacement = claim.result(timeout=5)
        self.assertEqual(replacement.outcome, CREATED)
        self.assert_saved(self.projects, self.creator, (replacement.project,))
        self.assertEqual(self.projects.claim(self.creator, "old-command").outcome, DELETED)

    def test_publication_winning_fence_stales_confirmation_and_preserves_committed_usage(self):
        project = self.projects.claim(self.creator, "publish-first").project
        confirmation = self.projects.delete_confirmation(self.creator, project.id)
        entered, release = Event(), Event()
        waiting = observe_contention(self.store)
        publisher = UsagePublisher(self.store, self.creator.account, PROGRAM, project.id)

        def pending(current):
            self.assertIsNotNone(self.store.attach_source_if_empty(current.account, current.program,
                                                                    current.id, "committed-source"))
            entered.set()
            if not release.wait(timeout=5):
                raise RuntimeError("test did not release publication")

        with ThreadPoolExecutor(max_workers=2) as pool:
            publication = pool.submit(publisher.publish, NOW, pending)
            try:
                self.assertTrue(entered.wait(timeout=5))
                deletion = pool.submit(self.projects.delete_project, self.creator, confirmation)
                self.assertTrue(waiting.wait(timeout=5))
            finally:
                release.set()
            self.assertTrue(publication.result(timeout=5))
            self.assertEqual(deletion.result(timeout=5).reason, STALE_CONFIRMATION)
        events = self.masters.consumptions(self.creator.account)
        self.assertEqual(len(events), 1)
        self.assertEqual(self.projects.open(self.creator, project.id).source, "committed-source")
        fresh = self.projects.delete_confirmation(self.creator, project.id)
        self.assertEqual(self.projects.delete_project(self.creator, fresh), DeleteResult(DELETED))
        replacement = self.projects.claim(self.creator, "replacement").project
        self.assertFalse(publisher.publish(NOW))
        self.assert_saved(self.projects, self.creator, (replacement,))
        self.assertEqual(self.masters.consumptions(self.creator.account), events)

    def test_deletion_winning_fence_refuses_waiting_publication_without_consumption(self):
        project = self.projects.claim(self.creator, "delete-first").project
        confirmation = self.projects.delete_confirmation(self.creator, project.id)
        pending, release = Event(), Event()
        waiting = observe_contention(self.store)
        publisher = UsagePublisher(self.store, self.creator.account, PROGRAM, project.id)

        def prepare_result(outcome, **kwargs):
            if outcome == DELETED:
                pending.set()
                if not release.wait(timeout=5):
                    raise RuntimeError("test did not release deletion")
            return DeleteResult(outcome, **kwargs)

        with patch("hosted.projects.DeleteResult", side_effect=prepare_result), \
                ThreadPoolExecutor(max_workers=2) as pool:
            deletion = pool.submit(self.projects.delete_project, self.creator, confirmation)
            try:
                self.assertTrue(pending.wait(timeout=5))
                publication = pool.submit(publisher.publish, NOW)
                self.assertTrue(waiting.wait(timeout=5))
            finally:
                release.set()
            self.assertEqual(deletion.result(timeout=5), DeleteResult(DELETED))
            self.assertFalse(publication.result(timeout=5))
        self.assert_saved(self.projects, self.creator, ())
        self.assertEqual(self.masters.consumptions(self.creator.account), ())
        for account, program in ((self.other.account, PROGRAM), (self.creator.account, "beta")):
            self.assertFalse(UsagePublisher(self.store, account, program, project.id).publish(NOW))

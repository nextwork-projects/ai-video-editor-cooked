"""Contract tests for saving and pinning approved named styles."""
import io
import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import FrozenInstanceError, asdict, replace
from datetime import datetime, timedelta, timezone
from threading import Barrier, Event
from unittest import TestCase
from unittest.mock import Mock, patch

from hosted.access import ELIGIBILITY_DENIED, InMemoryWaitlist, new_access
from hosted.admission import DEVELOPMENT, PAYMENT, STAGING, GrantEvent, new_admission
from hosted.entitlements import Entitlements, InMemoryPolicyStore, PolicyRecord, SCOPE_PROGRAM
from hosted.projects import DELETED, STALE_CONFIRMATION, DeleteResult, InMemoryProjects, Projects, StylePin
from hosted.style_analysis import AnalysisReport, CaptionGuidance, PacingGuidance
from hosted.style_drafts import (STYLE_REFERENCE, InMemoryStyleDrafts, ReferenceObject, StyleDrafts,
                                 StyleDraftWorker)
from hosted.test_projects import observe_contention


NOW = datetime(2026, 11, 22, tzinfo=timezone.utc)
CAPTIONS = CaptionGuidance(True, 70, 4, 3, 1, "sentence")
REFERENCES = ("private-id-b", "private-id-c", "private-id-a")
BRIEF = "private creator brief"


class NamedStylesTests(TestCase):
    def setUp(self):
        addresses = ("creator@example.com", "another@example.com")
        self.access = new_access(addresses)
        self.owner, self.other = (self.access.verify(
            self.access.request(address, timedelta(minutes=5), at=NOW).token, at=NOW)
            for address in addresses)
        self.drafts = InMemoryStyleDrafts()
        self.references = Mock()
        self.references.resolve.side_effect = lambda scope, id_: ReferenceObject(id_, scope, STYLE_REFERENCE, True)
        self.references.open_media.side_effect = lambda *_: io.BytesIO(b"media")
        self.analyzer = Mock()

        def analyze(sources, *_):
            for source in sources:
                with source():
                    pass
            return AnalysisReport(captions=CAPTIONS, pacing=PacingGuidance(4),
                                  caption_indices=(0, 1, 2), pacing_indices=(0, 1, 2))

        self.analyzer.analyze.side_effect = analyze
        self.admission = self.admit()
        self.project_store = InMemoryProjects()
        self.projects = self.project_api(self.project_store, self.admission)
        self.api = self.style_api(self.admission, self.projects)

    def admit(self, environment=DEVELOPMENT, program="early_access"):
        admission = new_admission(environment, self.access.waitlist, self.access.accounts, program=program)
        for i, principal in enumerate((self.owner, self.other)):
            admission.accept(GrantEvent(f"payment-{i}", PAYMENT, environment, principal.account, NOW), at=NOW)
        return admission

    def project_api(self, store, admission):
        policies = InMemoryPolicyStore()
        policies.add(PolicyRecord("v1", SCOPE_PROGRAM, admission.program, 1, 2, NOW))
        return Projects(store, admission, Entitlements(policies, store), clock=lambda: NOW)

    def style_api(self, admission, projects=None):
        return StyleDrafts(self.drafts, admission, private_references=self.references, projects=projects)

    def proposal(self, *, approved=True, api=None, admission=None, owner=None):
        api, admission, owner = api or self.api, admission or self.admission, owner or self.owner
        pending = api.submit(owner, traits=("captions", "pacing"), instructions=BRIEF, reference_ids=REFERENCES)
        worker = StyleDraftWorker(self.drafts, admission, self.analyzer, private_references=self.references)
        self.assertTrue(worker.run(pending.draft_id))
        proposal = api.status(owner, pending.draft_id)
        self.assertEqual(proposal.outcome, "complete")
        if approved:
            proposal = api.approve(owner, proposal.draft_id, version=proposal.version)
            self.assertTrue(proposal.approved)
        return proposal

    def save(self, proposal, name, *, api=None, owner=None):
        return (api or self.api).save_style(owner or self.owner, proposal.draft_id,
                                            version=proposal.version, name=name)

    def select(self, project_id, style, **kwargs):
        return self.api.select_style(self.owner, project_id, style_id=style.id, version=style.version, **kwargs)

    def test_save_exact_snapshot_without_project_or_private_data(self):
        measured = self.proposal(approved=False)
        corrected = self.api.correct(self.owner, measured.draft_id, version=measured.version,
                                     pacing=PacingGuidance(7))
        approved = self.api.approve(self.owner, corrected.draft_id, version=corrected.version)
        self.assertFalse(approved.selectable)
        self.assertEqual(self.projects.saved(self.owner).projects, ())
        first = self.save(approved, "  Measured cut  ")
        second = self.save(approved, "Alternate name")
        self.assertEqual((first.outcome, second.outcome), ("saved", "saved"))
        self.assertNotEqual(first.style.id, second.style.id)
        self.assertNotEqual(first.style.id, approved.draft_id)
        self.assertEqual(first.style.name, "Measured cut")
        self.assertEqual(first.style.version, approved.version)
        self.assertEqual(first.style.guidance, approved.draft)
        self.assertEqual(self.api.list_styles(self.owner).styles, (first.style, second.style))
        self.assertEqual(self.projects.saved(self.owner).projects, ())

        record = self.drafts._styles[first.style.id]
        binding = self.drafts._records[approved.draft_id].reference_set
        self.assertIs(record.reference_set, binding)
        self.assertEqual((binding.kind, binding.ids), (STYLE_REFERENCE, REFERENCES))
        for obj, field, value in ((first.style, "name", "Replacement"), (first.style.guidance.pacing, "cuts_per_min", 8),
                                  (record, "reference_set", None), (binding, "ids", ("other-id",))):
            with self.assertRaises(FrozenInstanceError):
                setattr(obj, field, value)
        encoded = json.dumps(asdict(self.api.list_styles(self.owner)))
        for private in (*REFERENCES, BRIEF, approved.draft_id, self.owner.account, self.owner.address):
            self.assertNotIn(private, encoded)
        self.assertEqual(self.references.resolve.call_count, 6)
        self.assertEqual(self.references.open_media.call_count, 3)
        self.analyzer.analyze.assert_called_once()

    def test_durable_catalog_bridge_keeps_owned_versions_and_name_concurrency(self):
        import tempfile
        from pathlib import Path
        from hosted.persistence import open_database, SqliteStyleCatalog
        from hosted.edits import StyleCatalog
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        db = open_database(root / "catalog.sqlite3")
        self.addCleanup(db.close)
        second_db = open_database(root / "catalog.sqlite3")
        self.addCleanup(second_db.close)
        catalog, other_catalog = SqliteStyleCatalog(db), SqliteStyleCatalog(second_db)
        self.drafts._catalog = catalog
        proposal = self.proposal()
        first = self.save(proposal, "Durable name").style
        self.assertEqual(self.save(proposal, "Durable name").style, first)
        resolver = StyleCatalog(other_catalog)
        # The same opaque style ID in another account cannot shadow a valid owned pin.
        resolver.add(self.other.account, self.admission.program, first.id, first.version,
                     {"captions": CaptionGuidance(False)}, name="Other owner's style")
        pin = StylePin(first.id, first.version, "video-local")
        exact = resolver.resolve((self.owner.account, self.admission.program, "unused"), pin)
        self.assertEqual(exact.guidance["captions"]["present"], True)
        self.assertEqual(exact.instructions, "video-local")
        resolver.add(self.owner.account, self.admission.program, first.id, "unapproved", {},
                     name="Durable name", approved=False)
        self.assertEqual(self.api.list_styles(self.owner).styles, (first,))
        fresh_drafts = InMemoryStyleDrafts(catalog=other_catalog)
        fresh_api = StyleDrafts(fresh_drafts, self.admission, projects=self.projects)
        self.assertEqual(fresh_api.list_styles(self.owner).styles, (first,))
        self.assertEqual(fresh_api.save_style(self.owner, proposal.draft_id, version=proposal.version,
                                               name="Durable name").style, first)
        project = self.projects.claim(self.owner, "cold-select").project
        self.assertEqual(fresh_api.select_style(self.owner, project.id, style_id=first.id,
                                                 version=first.version).outcome, "selected")

        staging_admission = self.admit(STAGING)
        staging_projects = self.project_api(InMemoryProjects(), staging_admission)
        staging_drafts = InMemoryStyleDrafts(catalog=other_catalog)
        staging_api = StyleDrafts(staging_drafts, staging_admission, private_references=self.references,
                                  projects=staging_projects)
        staged = staging_api.submit(self.owner, traits=("captions",), instructions=BRIEF,
                                    reference_ids=REFERENCES)
        self.assertTrue(StyleDraftWorker(staging_drafts, staging_admission, self.analyzer,
                                         private_references=self.references).run(staged.draft_id))
        staged_proposal = staging_api.status(self.owner, staged.draft_id)
        staged_proposal = staging_api.approve(self.owner, staged.draft_id, version=staged_proposal.version)
        self.assertEqual(staging_api.save_style(self.owner, staged_proposal.draft_id,
                                                version=staged_proposal.version, name="Staging only").reason,
                         "catalog_unavailable")
        staging_project = staging_projects.claim(self.owner, "staging-select").project
        self.assertEqual(staging_api.select_style(self.owner, staging_project.id, style_id=first.id,
                                                  version=first.version).reason, "unknown_style")
        self.assertEqual(fresh_api.list_styles(self.owner).styles, (first,))

        another = self.proposal()
        self.assertEqual(self.save(another, "Durable name").reason, "duplicate_name")
        self.assertEqual(fresh_api.list_styles(self.owner).styles, (first,))
        barrier = Barrier(2, timeout=5)
        def save(port):
            barrier.wait()
            return port.save_approved(self.api._scope(self.owner.account), proposal.draft_id,
                                      proposal.version, "Concurrent durable", proposal.draft)
        with ThreadPoolExecutor(2) as pool:
            results = tuple(pool.map(save, (catalog, other_catalog)))
        self.assertEqual(results[0], results[1])
        self.assertEqual(len(self.api.list_styles(self.owner).styles), 2)

    def test_names_are_trimmed_validated_and_normalized_for_uniqueness(self):
        approved = self.proposal()
        for invalid in (None, {}, " \u2003 ", "a" * 101, "\tHey", "Hi\n", "a\x00b", "a\x85b", "a\ud800",
                        " \u200b \u2060\u200d\u200c\ufeff ", "\u200d\ufe0f",
                        "a\u061cb", "a\u200eb", "a\u202eb", "a\u2067b"):
            with self.subTest(name=invalid):
                self.assertEqual(self.save(approved, invalid).reason, "invalid_name")
        limit = self.save(approved, " " + "é" * 100 + " ")
        self.assertEqual(limit.style.name, "é" * 100)
        self.assertEqual(self.save(approved, "e\u0301" * 100), limit)
        self.assertEqual(self.save(approved, "e\u0301" * 101).reason, "invalid_name")
        joined_name = "کار\u200cگاه 👩\u200d💻"
        joined = self.save(approved, joined_name)
        self.assertEqual(joined.style.name, joined_name)
        first = self.save(approved, "Café Straße")
        self.assertEqual(self.save(approved, " Cafe\u0301 Straße "), first)
        for duplicate in ("CAFÉ STRASSE", "Ｃafé Straße"):
            denial = self.save(approved, duplicate)
            self.assertEqual(denial.reason, "duplicate_name")
            self.assertIsNone(denial.style)
            self.assertIn("another name", denial.guidance)
        self.assertEqual(self.save(self.proposal(), first.style.name).reason, "duplicate_name")
        self.assertEqual(self.api.list_styles(self.owner).styles, (limit.style, joined.style, first.style))

    def test_no_new_save_without_current_approval_but_exact_retry_survives_correction(self):
        measured = self.proposal(approved=False)
        self.assertEqual(self.save(measured, "Draft").reason, "approval_required")
        approved = self.api.approve(self.owner, measured.draft_id, version=measured.version)
        saved = self.save(approved, "Approved")
        revised = self.api.correct(self.owner, measured.draft_id, version=approved.version, pacing=PacingGuidance(9))
        for proposal in (approved, revised):
            denial = self.save(proposal, "Not approved")
            self.assertEqual(denial.reason, "approval_required")
            self.assertIn("approve the current", denial.guidance)
        self.assertEqual(self.save(approved, "Approved"), saved)
        self.assertEqual(self.api.list_styles(self.owner).styles, (saved.style,))
        approved_revision = self.api.approve(self.owner, revised.draft_id, version=revised.version)
        self.assertTrue(approved_revision.approved)
        self.assertEqual(self.save(approved, "Stale after reapproval").reason, "approval_required")
        self.assertEqual(self.api.list_styles(self.owner).styles, (saved.style,))
        self.assertEqual(self.save(approved_revision, "Approved").reason, "duplicate_name")
        self.assertEqual(self.save(approved_revision, "Revision").style.guidance, revised.draft)
        self.assertEqual(saved.style.guidance, approved.draft)

    def test_missing_and_foreign_resources_return_the_same_recovery(self):
        approved = self.proposal()
        saved = self.save(approved, "Private").style
        claimed = self.projects.claim(self.owner, "project").project
        foreign = self.projects.claim(self.other, "other").project
        for admission, principal in ((self.admission, self.other), (self.admit(STAGING), self.owner),
                                     (self.admit(program="different"), self.owner)):
            with self.subTest(program=admission.program, environment=admission.environment, principal=principal):
                projects = self.project_api(InMemoryProjects(), admission)
                api = self.style_api(admission, projects)
                self.assertEqual(api.list_styles(principal).styles, ())
                missing_draft = api.save_style(principal, "0" * 32, name="Private", version=approved.version)
                self.assertEqual(missing_draft.reason, "unknown_draft")
                self.assertEqual(api.save_style(principal, approved.draft_id, name="Private", version=approved.version),
                                 missing_draft)
                missing_style = api.select_style(principal, claimed.id, style_id="style_" + "0" * 32,
                                                 version=saved.version)
                self.assertEqual(missing_style.reason, "unknown_style")
                self.assertEqual(api.select_style(principal, claimed.id, style_id=saved.id, version=saved.version),
                                 missing_style)
                local = self.proposal(api=api, admission=admission, owner=principal)
                self.assertNotEqual(self.save(local, "Private", api=api, owner=principal).style.id, saved.id)

        missing_project = self.select("0" * 32, saved)
        self.assertEqual(missing_project.reason, "unknown_project")
        self.assertEqual(self.select(foreign.id, saved), missing_project)
        self.assertEqual(self.projects.open(self.other, foreign.id), foreign)
        self.assertEqual(self.projects.open(self.owner, claimed.id), claimed)
        self.assertEqual(self.api.list_styles(self.owner).styles, (saved,))

    def test_requires_verified_identity_and_shared_admission(self):
        with self.assertRaisesRegex(ValueError, "same Admission"):
            self.style_api(self.admit(), self.projects)
        forged = replace(self.owner, address=self.other.address)
        for principal in (None, forged):
            self.assertEqual(self.api.list_styles(principal).reason, "no_identity_context")
            self.assertEqual(self.api.save_style(principal, "", version="", name="").reason, "no_identity_context")
            self.assertEqual(self.api.select_style(principal, "", style_id="", version="").reason, "no_identity_context")

    def test_project_store_cannot_be_composed_in_another_environment(self):
        project = self.projects.claim(self.owner, "project").project
        with self.assertRaisesRegex(ValueError, "different environment"):
            self.project_api(self.project_store, self.admit(STAGING))
        with self.assertRaisesRegex(ValueError, "different environment"):
            self.project_api(self.project_store, self.admit(STAGING, program="different"))
        same_environment = self.project_api(self.project_store, self.admit(DEVELOPMENT))
        self.assertEqual(same_environment.open(self.owner, project.id), project)

    def test_admission_lapse_blocks_save_and_select_but_not_owner_reads(self):
        approved = self.proposal()
        saved = self.save(approved, "Existing").style
        project = self.projects.claim(self.owner, "project").project
        with patch.object(self.admission, "waitlist", InMemoryWaitlist([self.other.address])):
            save = self.save(approved, "New")
            select = self.select(project.id, saved)
            decision = self.admission.evaluate(self.owner)
            self.assertEqual(decision.state, ELIGIBILITY_DENIED)
            for result in (save, select, self.save(approved, "Existing")):
                self.assertEqual((result.outcome, result.reason, result.guidance),
                                 ("denied", decision.state, decision.guidance))
                self.assertIsNone(result.style)
                self.assertIsNone(result.project)
            self.assertEqual(self.api.list_styles(self.owner).styles, (saved,))
            self.assertEqual(self.api.status(self.owner, approved.draft_id), approved)
            self.assertEqual(self.projects.open(self.owner, project.id), project)
        self.assertEqual(self.select(project.id, saved).outcome, "selected")

    def test_video_instruction_character_limit(self):
        saved = self.save(self.proposal(), "Style").style
        project = self.projects.claim(self.owner, "project").project
        maximum = "é" * 4000
        denied = self.select(project.id, saved, instructions=maximum + "é")
        self.assertEqual(denied.reason, "invalid_instructions")
        self.assertIn("4,000", denied.guidance)
        self.assertEqual(self.projects.open(self.owner, project.id), project)
        self.assertEqual(self.select(project.id, saved, instructions=maximum).outcome, "selected")
        self.assertEqual(self.projects.open(self.owner, project.id).style_pin.instructions, maximum)

    def test_exact_pin_is_idempotent_project_local_and_invalidates_deletion_preview(self):
        approved = self.proposal()
        project = self.projects.claim(self.owner, "project").project
        before = self.projects.delete_confirmation(self.owner, project.id)
        self.project_store.append_master_consumption(self.owner.account, at=NOW, reference="existing")
        usage = self.project_store.snapshot(self.owner.account)

        proposal_denial = self.api.select_style(self.owner, project.id, style_id=approved.draft_id,
                                                version=approved.version)
        self.assertEqual(proposal_denial.reason, "unknown_style")
        saved = self.save(approved, "Exact").style
        revised = self.api.correct(self.owner, approved.draft_id, version=approved.version,
                                   pacing=PacingGuidance(10))
        alternate_approval = self.api.approve(self.owner, approved.draft_id, version=revised.version)
        alternate = self.save(alternate_approval, "Alternate").style
        catalog = self.api.list_styles(self.owner)
        for version in (None, "0" * 32, alternate.version):
            stale = self.api.select_style(self.owner, project.id, style_id=saved.id, version=version)
            self.assertEqual(stale.reason, "stale_version")
            self.assertIn("Reload saved styles", stale.guidance)
        self.assertEqual(self.select(project.id, saved, instructions={}).reason, "invalid_instructions")
        self.assertEqual(self.projects.open(self.owner, project.id), project)

        instructions = "  Cadence for this video only.\n"
        chosen = self.select(project.id, saved, instructions=instructions)
        expected = replace(project, style_pin=StylePin(saved.id, saved.version, instructions))
        self.assertEqual(chosen.outcome, "selected")
        self.assertEqual(chosen.project, expected)
        self.assertEqual(self.projects.open(self.owner, project.id), expected)
        with self.assertRaises(FrozenInstanceError):
            chosen.project.style_pin.version = "different"
        # An identical repeat must not publish a second replacement object.
        self.assertIs(self.select(project.id, saved, instructions=instructions).project, chosen.project)
        for conflict in (self.select(project.id, saved), self.select(project.id, alternate, instructions=instructions)):
            self.assertEqual(conflict.reason, "style_pin_conflict")
            self.assertIn("Open the project", conflict.guidance)
        self.assertEqual(self.projects.open(self.owner, project.id), expected)
        self.assertEqual(self.projects.delete_project(self.owner, before).reason, STALE_CONFIRMATION)
        preview = self.projects.delete_confirmation(self.owner, project.id)
        self.assertNotEqual(before.contents, preview.contents)
        self.assertEqual(self.project_store.snapshot(self.owner.account), usage)
        self.assertEqual(self.projects.delete_project(self.owner, preview).outcome, DELETED)
        self.assertEqual(self.select(project.id, saved).reason, "unknown_project")
        self.assertEqual(self.api.list_styles(self.owner), catalog)
        new_project = self.projects.claim(self.owner, "replacement").project
        self.assertEqual(self.select(new_project.id, saved).project.style_pin, StylePin(saved.id, saved.version))
        self.assertEqual(self.api.list_styles(self.owner), catalog)
        self.assertEqual(self.project_store.snapshot(self.owner.account), usage)
        self.assertEqual(self.references.resolve.call_count, 6)
        self.assertEqual(self.references.open_media.call_count, 3)
        self.analyzer.analyze.assert_called_once()
        for private in (*REFERENCES, BRIEF, approved.draft_id):
            self.assertNotIn(private, json.dumps(asdict(chosen), default=str))

    def test_non_setup_project_is_unchanged_even_for_identical_pin(self):
        draft = self.proposal()
        style = self.save(draft, "Style").style
        project = self.projects.claim(self.owner, "project").project
        advanced = replace(project, stage="cut", style_pin=StylePin(style.id, style.version))
        projects = self.project_api(InMemoryProjects((advanced,)), self.admission)
        api = self.style_api(self.admission, projects)
        result = api.select_style(self.owner, project.id, style_id=style.id, version=style.version)
        self.assertEqual(result.reason, "project_not_in_setup")
        self.assertIn("Open the project", result.guidance)
        self.assertEqual(projects.open(self.owner, project.id), advanced)

    def test_concurrent_normalized_name_collision_and_exact_retries(self):
        proposals = self.proposal(), self.proposal()
        ready = Barrier(2, timeout=5)

        def save(request):
            ready.wait()
            return self.save(*request)

        with ThreadPoolExecutor(2) as pool:
            results = tuple(pool.map(save, zip(proposals, ("Café", "CAFE\u0301"))))
        self.assertCountEqual([result.reason for result in results], (None, "duplicate_name"))
        winner = next(result for result in results if result.outcome == "saved")
        self.assertEqual(self.api.list_styles(self.owner).styles, (winner.style,))
        ready = Barrier(2, timeout=5)
        with ThreadPoolExecutor(2) as pool:
            results = tuple(pool.map(save, [(proposals[0], "New name")] * 2))
        self.assertEqual(results[0], results[1])
        self.assertEqual(self.api.list_styles(self.owner).styles, (winner.style, results[0].style))

    def test_concurrent_conflicting_pins_publish_exactly_one(self):
        proposal = self.proposal()
        styles = [self.save(proposal, name).style for name in ("First", "Second")]
        project = self.projects.claim(self.owner, "project").project
        ready = Barrier(2, timeout=5)

        def select(style):
            ready.wait()
            return self.select(project.id, style, instructions=style.name)

        with ThreadPoolExecutor(2) as pool:
            results = tuple(pool.map(select, styles))
        self.assertCountEqual([result.reason for result in results], (None, "style_pin_conflict"))
        winner = next(result.project for result in results if result.outcome == "selected")
        self.assertEqual(self.projects.open(self.owner, project.id), winner)
        self.assertIn(winner.style_pin, [StylePin(style.id, style.version, style.name) for style in styles])

    def test_pin_and_delete_contend_on_the_project_fence_in_both_orders(self):
        saved = self.save(self.proposal(), "Style").style
        waiting = observe_contention(self.project_store)
        for pin_first in (True, False):
            with self.subTest(pin_first=pin_first):
                project = self.projects.claim(self.owner, f"project-{pin_first}").project
                preview = self.projects.delete_confirmation(self.owner, project.id)
                entered, release = Event(), Event()
                waiting.clear()

                def pause():
                    entered.set()
                    if not release.wait(5):
                        raise RuntimeError("test did not release the publication fence")

                def prepare_pin(record, **changes):
                    if "style_pin" in changes:
                        pause()
                    return replace(record, **changes)

                def prepare_delete(outcome, **kwargs):
                    if outcome == DELETED:
                        pause()
                    return DeleteResult(outcome, **kwargs)

                def pin():
                    return self.select(project.id, saved)

                def delete():
                    return self.projects.delete_project(self.owner, preview)

                target, prepare = ("replace", prepare_pin) if pin_first else ("DeleteResult", prepare_delete)
                with patch(f"hosted.projects.{target}", side_effect=prepare), ThreadPoolExecutor(2) as pool:
                    first = pool.submit(pin if pin_first else delete)
                    try:
                        self.assertTrue(entered.wait(5))
                        second = pool.submit(delete if pin_first else pin)
                        self.assertTrue(waiting.wait(5), "competing operation did not wait on the project fence")
                    finally:
                        release.set()
                    results = first.result(timeout=5), second.result(timeout=5)
                    selection, deletion = results if pin_first else reversed(results)
                if pin_first:
                    self.assertEqual(selection.outcome, "selected")
                    self.assertEqual(deletion.reason, STALE_CONFIRMATION)
                    self.assertEqual(self.projects.open(self.owner, project.id), selection.project)
                    current = self.projects.delete_confirmation(self.owner, project.id)
                    self.assertEqual(self.projects.delete_project(self.owner, current).outcome, DELETED)
                else:
                    self.assertEqual(deletion.outcome, DELETED)
                    self.assertEqual(selection.reason, "unknown_project")
                self.assertEqual(self.projects.saved(self.owner).projects, ())
                self.assertEqual(self.api.list_styles(self.owner).styles, (saved,))

    def test_correction_and_save_serialize_in_both_orders(self):
        waiting = observe_contention(self.drafts)
        for save_first in (True, False):
            with self.subTest(save_first=save_first):
                approved = self.proposal()
                waiting.clear()
                in_lock, release = Event(), Event()
                name = f"Style {save_first}"

                def token(_):
                    if not in_lock.is_set():
                        in_lock.set()
                        if not release.wait(5):
                            raise RuntimeError("test did not release lock")
                        return "a" * 32
                    return "b" * 32

                def save():
                    return self.save(approved, name)

                def correct():
                    return self.api.correct(self.owner, approved.draft_id, version=approved.version,
                                            pacing=PacingGuidance(9))

                with patch("hosted.style_drafts.secrets.token_hex", side_effect=token), ThreadPoolExecutor(2) as pool:
                    first = pool.submit(save if save_first else correct)
                    try:
                        self.assertTrue(in_lock.wait(5))
                        second = pool.submit(correct if save_first else save)
                        self.assertTrue(waiting.wait(5))
                    finally:
                        release.set()
                    results = first.result(timeout=5), second.result(timeout=5)
                    saved, revised = results if save_first else reversed(results)
                self.assertEqual(self.api.status(self.owner, approved.draft_id), revised)
                self.assertFalse(revised.approved)
                if save_first:
                    self.assertEqual(saved.style.guidance, approved.draft)
                    self.assertEqual(saved.style.version, approved.version)
                else:
                    self.assertEqual(saved.reason, "approval_required")
                self.assertEqual([style.name for style in self.api.list_styles(self.owner).styles], ["Style True"])

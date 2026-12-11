"""The hosted application service: composition, request-shaped operations and public views.

This module owns no policy. Account identity, admission, entitlements, projects and deletion come
from the existing callable cores; here they are composed once, over the durable SQLite adapters, and
exposed as small operations that an HTTP adapter can call. Every operation takes an authenticated
`Principal` (or a session cookie resolved to one) rather than an account id from a request.

`ApiError` is the only failure shape a route returns: a stable code, a short message, optional
guidance. Unexpected exceptions are not turned into success and their text is not returned.
"""
from __future__ import annotations

import os
import re
import sqlite3
import threading
from dataclasses import dataclass
from datetime import timedelta, timezone
from pathlib import Path

from .. import builtin_styles
from ..access import Access, AccessError, ELIGIBILITY_DENIED, Principal
from ..admission import PRODUCTION, Admission
from ..config import Config
from ..cuts import Cuts, CutError
from ..edits import Edits, EditError, StyleCatalog
from ..learning import Learning, LearningError
from ..masters import Masters, MasterError
from ..private_references import MAX_REFERENCE_BYTES, PrivateReferenceStore, ReferenceError
from ..style_analysis import (TeardownAnalysis, deepgram_egress_consented, deepgram_key,
                              deepgram_transcriber, default_transcriber)
from ..style_drafts import DraftScope, InMemoryStyleDrafts, StyleDraftWorker, StyleDrafts
from ..entitlements import PROGRAM, SCOPE_PROGRAM, EntitlementError, Entitlements, seed_early_access_defaults
from ..mailbox import LocalOutbox, OutboxError
from ..persistence import (
    SCHEMA_VERSION, Database, SqliteAccounts, SqliteCuts, SqliteEdits, SqliteEventLog, SqliteGrants,
    SqliteLinks, SqliteMasterHistory, SqlitePolicyStore, SqliteProjects, SqliteSessions,
    SqliteStyleCatalog, SqliteLearning, open_database,
)
from ..projects import (
    DELETE_CONFIRMATION_MESSAGE, DeleteConfirmation, ProjectError, Projects,
)
from ..uploads import FFmpegValidator, MediaConfig, Uploads
from ..waitlist import FileWaitlist

MAX_EMAIL_LENGTH = 320
MAX_TOKEN_LENGTH = 200
MAX_COMMAND_LENGTH = 200
MAX_PROJECT_ID_LENGTH = 64
PROJECT_ID = re.compile(r"^[0-9a-f]{32}$")
COMMAND = re.compile(r"^[A-Za-z0-9._:-]{8,200}$")
SESSION_COOKIE = "kembar_session"
UPLOAD_TTL = timedelta(minutes=15)
# Development media acceptance only. The product's media policy is an open owner decision.
DEVELOPMENT_MEDIA = MediaConfig(
    containers=("mov", "matroska"),
    video_codecs=("h264", "hevc"),
    audio_codecs=("aac", "mp3", "opus", "pcm_s16le"),
    require_audio=True,
    probe_timeout=60,
    decode_timeout=300,
)
UPLOAD_ERRORS = {
    "no_identity_context": (401, "Sign in to upload footage."),
    "unknown_project": (404, "That project is not available."),
    "source_occupied": (409, "This project already has footage. Use a project with an empty source."),
    "file_too_large": (413, "Choose footage at most 2,000,000,000 bytes."),
    "media_rejected": (422, "Upload a video with the configured container, codecs and audio."),
    "upload_expired": (410, "Start a new upload and send the complete file."),
    "unknown_upload": (410, "This upload is not available. Start a new upload."),
    "validation_unavailable": (503, "Retry when the configured media service is available."),
    "upload_unavailable": (503, "Retry when the upload service is available."),
    "upload_failed": (503, "Retry with a new upload when the service is available."),
}
STYLE_ERRORS = {
    "no_identity_context": (401, "Sign in to select a style."),
    "unknown_style": (404, "This style is not available. Reload saved styles and choose one."),
    "unknown_project": (404, "That project is not available."),
    "unknown_draft": (404, "This draft is not available."),
    "stale_version": (409, "Reload saved styles and review the version before selecting it."),
    "style_pin_conflict": (409, "Open the project to review its saved style and instructions."),
    "project_not_in_setup": (409, "Open the project to continue from its current stage."),
    "approval_required": (409, "Review and approve the current style proposal."),
    "duplicate_name": (409, "Choose another name for this style."),
    "invalid_instructions": (422, "Enter up to 4,000 characters of video instructions or leave them out."),
    "invalid_name": (400, "Enter a name of 1-100 characters without control characters."),
    "invalid_version": (400, "Provide the version of the style proposal you reviewed."),
    "catalog_unavailable": (503, "Reload saved styles or retry the same save."),
    "selection_unavailable": (503, "Open the project and retry when selection is available."),
}
DRAFT_ERRORS = {
    "no_identity_context": (401, "Sign in to request a style draft."),
    "unknown_draft": (404, "This draft is not available."),
    "invalid_traits": (400, "Select captions, pacing, or both."),
    "invalid_instructions": (400, "Describe what to study in 1-4,000 characters of plain text."),
    "invalid_source": (400, "Choose one source for the draft."),
    "invalid_references": (400, "Choose 3-6 distinct validated references."),
    "invalid_correction": (400, "Provide adjusted caption or pacing settings."),
    "unmeasured_trait": (409, "Only measured traits can be corrected."),
    "unchanged_correction": (409, "Change at least one measured setting to revise the proposal."),
    "not_reviewable": (409, "There is no measured style proposal to review yet."),
    "not_cancellable": (409, "Only a running analysis can be cancelled."),
    "stale_version": (409, "Review the current style proposal before taking this action."),
    "reference_route_unavailable": (503, "Private reference intake is unavailable."),
    "draft_unavailable": (503, "Retry when the draft service is available."),
    "catalog_unavailable": (503, "Reload saved styles or retry the same save."),
}
REFERENCE_ERRORS = {
    "invalid_scope": (401, "Sign in again to analyze references."),
    "invalid_length": (400, "Choose a non-empty reference video within the size limit."),
    "length_mismatch": (400, "Retry with the complete file and its exact size."),
    "invalid_stream": (400, "Retry with one bounded binary file stream."),
    "file_too_large": (413, "Choose a smaller reference video."),
    "media_rejected": (422, "Choose a supported, complete video with an audio track."),
    "upload_failed": (503, "Retry when the reference service is available."),
    "reference_unavailable": (404, "Choose references again."),
}

BRAND_ASSETS = ("lockup-dark.svg", "lockup-light.svg", "favicon.svg", "mark.svg", "avatar.svg")

# The confirmed reference routes. Analysis is not connected in this build, so the API exposes the
# route and its real coverage only. These counts come from the release contract, not a new decision.
REFERENCE_ROUTES = (
    {
        "id": "instagram",
        "title": "Latest Instagram videos",
        "requested": "10-15 latest videos from one account",
        "connected": False,
        "note": "Needs the retrieval provider and account authorization. Neither is set up in this build.",
    },
    {
        "id": "upload",
        "title": "Upload reference videos",
        "requested": "3-6 videos",
        "connected": True,
        "minimum": 3,
        "maximum": 6,
        "note": "Uploaded videos are stored privately on this server and analyzed into a style proposal you can review and save.",
    },
)


class ApiError(Exception):
    def __init__(self, status, code, message, *, guidance=None):
        super().__init__(f"{code}: {message}")
        self.status = status
        self.code = code
        self.message = message
        self.guidance = guidance

    def to_dict(self):
        payload = {"error": self.code, "message": self.message}
        if self.guidance:
            payload["guidance"] = self.guidance
        return payload


def _iso(value):
    if value is None:
        return None
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def project_view(project):
    return {
        "id": project.id,
        "created_at": _iso(project.created_at),
        "stage": project.stage,
        "has_source": project.source is not None,
        "style": style_view(project.style_pin),
        "instructions_count": len(project.instructions),
        "results_count": len(project.results),
        "edit_revision": project.edit_revision,
    }


def style_view(pin):
    if pin is None:
        return None
    return {"id": pin.style_id, "version": pin.version,
            "has_instructions": bool(pin.instructions)}


def _upload_error(result):
    reason = result.reason or "upload_unavailable"
    status, message = UPLOAD_ERRORS.get(reason, (403, "The upload could not be completed."))
    if result.guidance:
        message = result.guidance
    return ApiError(status, reason, message)


def _style_error(result):
    reason = result.reason or "catalog_unavailable"
    status, message = STYLE_ERRORS.get(reason, (403, "The style could not be selected."))
    if result.guidance:
        message = result.guidance
    return ApiError(status, reason, message)


def _draft_error(result):
    reason = result.reason or "draft_unavailable"
    status, message = DRAFT_ERRORS.get(reason, (403, "The style draft could not be reviewed."))
    if result.guidance:
        message = result.guidance
    return ApiError(status, reason, message)


def decision_view(decision):
    return decision.to_dict()


def _style_transcriber():
    """The reference transcriber for this host.

    Deepgram is the default when the operator supplied a key and explicitly consented to
    transcript egress (environment or the shared operator key file); the provisioned local
    Whisper model is the fallback. Reference audio never leaves the host without consent.
    """
    key = deepgram_key() if deepgram_egress_consented() else None
    return deepgram_transcriber(key) if key else default_transcriber()


@dataclass
class Composition:
    """One composed application. `close` releases the database handle."""

    config: Config
    database: Database
    waitlist: FileWaitlist
    access: Access
    admission: Admission
    sessions: SqliteSessions
    policies: SqlitePolicyStore
    master_history: SqliteMasterHistory
    store: SqliteProjects
    entitlements: Entitlements
    projects: Projects
    outbox: LocalOutbox
    cuts: Cuts
    uploads: Uploads
    references: PrivateReferenceStore
    style_catalog: StyleCatalog
    interpreter: object | None
    edits: Edits
    masters: Masters
    learning: Learning
    style_drafts: StyleDrafts
    style_worker: StyleDraftWorker

    def close(self):
        self.database.close()

    @classmethod
    def build(cls, config, *, database=None, interpreter="from_env"):
        if config.environment == PRODUCTION:
            # Config already refuses this; keep the invariant true for a hand-built config too.
            raise ValueError("this build has no production adapters; production is blocked")
        database = database if database is not None else open_database(config.database_path)
        waitlist = FileWaitlist(config.waitlist_file)
        accounts = SqliteAccounts(database)
        links = SqliteLinks(database)
        sessions = SqliteSessions(database)
        access = Access(waitlist, accounts, links, sessions)
        grants = SqliteGrants(database)
        events = SqliteEventLog(database)
        admission = Admission(config.environment, waitlist, accounts, grants, events)
        policies = SqlitePolicyStore(database)
        with database.transaction():  # Web and worker may first boot the same local database together.
            if not policies.records(SCOPE_PROGRAM, PROGRAM):
                seed_early_access_defaults(policies)
        master_history = SqliteMasterHistory(database)
        store = SqliteProjects(database, master_history, config.confirmation_secret)
        entitlements = Entitlements(policies, store, program=PROGRAM)
        projects = Projects(store, admission, entitlements)
        outbox = LocalOutbox(config.outbox_path)
        cuts_store = SqliteCuts(store)
        cuts = Cuts(projects, admission, config.state_dir, store=cuts_store,
                    playback_secret=config.confirmation_secret)
        uploads = Uploads(store, admission, cuts.sources, FFmpegValidator(DEVELOPMENT_MEDIA),
                          ttl=UPLOAD_TTL)
        catalog_store = SqliteStyleCatalog(database)
        style_catalog = StyleCatalog(catalog_store)
        references = PrivateReferenceStore(config.state_dir / "references",
                                           FFmpegValidator(DEVELOPMENT_MEDIA))
        style_store = InMemoryStyleDrafts(catalog=catalog_store)
        style_drafts = StyleDrafts(style_store, admission,
                                   private_references=references, projects=projects)
        style_worker = StyleDraftWorker(
            style_store, admission,
            TeardownAnalysis(validate_media=FFmpegValidator(DEVELOPMENT_MEDIA).validate,
                             max_bytes=MAX_REFERENCE_BYTES, workspace_root=config.state_dir,
                             transcriber=_style_transcriber(),
                             gemini_key=os.environ.get("KEMBAR_STYLE_GEMINI_API_KEY") or None),
            private_references=references)

        def cut_media(scope, revision):
            manifest = cuts.store.revision(scope, revision)
            if manifest is None:
                raise EditError("cut_unavailable")
            try:
                return cuts.videos.finalized_path(manifest["artifact"]["key"])
            except OSError:
                raise EditError("cut_unavailable") from None

        if interpreter == "from_env":
            from ..edit_interpretation import LocalInterpreter, OpenAIInterpreter
            if os.environ.get("KEMBAR_EDIT_INTERPRETER_PROVIDER") == "local":
                interpreter = LocalInterpreter()
            else:
                try:
                    interpreter = OpenAIInterpreter.from_env()
                except EditError:
                    interpreter = None
        learning_store = SqliteLearning(None, catalog_store)
        edits_store = SqliteEdits(store, cuts_store, learning=learning_store)
        edits = Edits(projects, admission, config.state_dir,
                      store=edits_store,
                      playback_secret=config.confirmation_secret,
                      styles=style_catalog, cut_media=cut_media, interpreter=interpreter)
        masters = Masters(edits, entitlements)
        learning_store.bind_edits(edits.store)
        learning = Learning(projects, store=learning_store)
        return cls(config, database, waitlist, access, admission, sessions, policies, master_history,
                   store, entitlements, projects, outbox, cuts, uploads, references, style_catalog,
                   interpreter, edits, masters, learning, style_drafts, style_worker)


class Application:
    """Request-shaped operations over a composition. Safe to share across request threads."""

    def __init__(self, composition):
        self.parts = composition
        self.config = composition.config
        self.origin = composition.config.origin
        self.style_worker = composition.style_worker
        self.style_dispatch = self._background_style

    def _background_style(self, draft_id):
        worker = self.style_worker
        if worker is None:
            return
        threading.Thread(target=worker.run, args=(draft_id,), daemon=True).start()

    # ------------------------------------------------------------------ identity
    def principal_for(self, session_id):
        if not session_id or not isinstance(session_id, str) or len(session_id) > 128:
            return None
        session = self.parts.sessions.by_id(session_id)
        if session is None:
            return None
        account = self.parts.access.accounts.by_id(session.account)
        if account is None:
            return None
        return Principal(account=account.id, address=account.address, session=session.id,
                         verified_at=session.issued_at)

    def request_link(self, email):
        if not isinstance(email, str) or not email.strip() or len(email) > MAX_EMAIL_LENGTH:
            raise ApiError(400, "invalid_request", "Enter the email address you registered with.")
        try:
            result = self.parts.access.request(email, self.config.link_ttl)
        except AccessError as error:
            raise ApiError(400, "invalid_request", error.message) from None
        if result.outcome == ELIGIBILITY_DENIED:
            return {"outcome": ELIGIBILITY_DENIED}
        origin = self.origin or "http://127.0.0.1"
        try:
            self.parts.outbox.deliver(result.address, result.token, result.expires_at, origin)
        except OutboxError:
            raise ApiError(503, "mail_unavailable",
                           "We could not record the sign-in link. Try again in a moment.") from None
        return {"outcome": result.outcome, "expires_at": _iso(result.expires_at)}

    def verify(self, token):
        if not isinstance(token, str) or not token.strip() or len(token) > MAX_TOKEN_LENGTH:
            raise ApiError(400, "link_invalid", "That sign-in link is not valid.")
        try:
            return self.parts.access.verify(token)
        except AccessError:
            raise ApiError(400, "link_invalid",
                           "That sign-in link has expired or was already used.",
                           guidance="Request a new sign-in link.") from None

    def sign_out(self, session_id):
        if isinstance(session_id, str) and session_id:
            self.parts.sessions.revoke(session_id)

    # ------------------------------------------------------------------- session
    def session_state(self, principal):
        if principal is None:
            return {"authenticated": False, "admission": None}
        decision = self.parts.admission.evaluate(principal)
        return {"authenticated": True, "admission": decision.to_dict()}

    # ---------------------------------------------------------------------- work
    def saved_work(self, principal):
        self._require(principal)
        try:
            saved = self.parts.projects.saved(principal)
        except EntitlementError:
            raise ApiError(503, "work_unavailable",
                           "Your saved work could not be loaded. Try again.") from None
        return {
            "state": saved.state,
            "projects": [project_view(project) for project in saved.projects],
            "project_allowance": decision_view(saved.project_allowance),
            "master_allowance": decision_view(saved.master_allowance),
        }

    def claim(self, principal, command):
        self._require(principal)
        if not isinstance(command, str) or not COMMAND.match(command):
            raise ApiError(400, "invalid_request", "A command identifier is required.")
        try:
            result = self.parts.projects.claim(principal, command)
        except ProjectError:
            raise ApiError(503, "work_unavailable",
                           "The project could not be created. Try again.") from None
        payload = {"outcome": result.outcome}
        if result.project is not None:
            payload["project"] = project_view(result.project)
        if result.reason is not None:
            payload["reason"] = result.reason
        if result.guidance is not None:
            payload["guidance"] = result.guidance
        return payload

    def open_project(self, principal, project_id):
        self._require(principal)
        if not isinstance(project_id, str) or not PROJECT_ID.match(project_id):
            raise ApiError(404, "not_found", "That project is not available.")
        try:
            view = project_view(self.parts.projects.open(principal, project_id))
            view["preview"] = self.parts.edits.status(principal, project_id)
            return view
        except (ProjectError, EditError):
            raise ApiError(404, "not_found", "That project is not available.") from None

    # -------------------------------------------------------------------- setup
    def _project_view(self, principal, project_id):
        try:
            return project_view(self.parts.projects.open(principal, project_id))
        except ProjectError:
            raise ApiError(404, "not_found", "That project is not available.") from None

    def upload_source(self, principal, project_id, declared_length, stream):
        self._require(principal)
        if not isinstance(project_id, str) or not PROJECT_ID.match(project_id):
            raise ApiError(404, "not_found", "That project is not available.")
        intent = self.parts.uploads.begin(principal, project_id, declared_length)
        if intent.outcome != "ready":
            raise _upload_error(intent)
        result = self.parts.uploads.receive(principal, intent.intent_id, stream)
        if result.outcome != "completed":
            raise _upload_error(result)
        return {"outcome": "completed", "project": self._project_view(principal, project_id)}

    def saved_styles(self, principal):
        self._require(principal)
        result = self.parts.style_drafts.list_styles(principal)
        if result.outcome != "listed":
            raise _style_error(result)
        mine = {style.id for style in result.styles}
        return {"styles": [{"id": style.id, "name": style.name, "version": style.version}
                           for style in result.styles],
                "builtin_styles": [builtin_styles.public_view(builtin, added=builtin.style_id in mine)
                                   for builtin in builtin_styles.load()]}

    def add_builtin_style(self, principal, handle):
        """Add one built-in style to the caller's own catalog. Idempotent: re-adding replays it."""
        self._require(principal)
        builtin = builtin_styles.get(handle)
        if builtin is None:
            raise ApiError(404, "unknown_style", STYLE_ERRORS["unknown_style"][1])
        try:
            decision = self.parts.admission.evaluate(principal)
        except Exception:
            raise ApiError(401, "no_identity_context", "Sign in to add a built-in style.") from None
        if not decision.allowed:
            raise ApiError(403, decision.state, decision.guidance)
        try:
            snapshot = self.parts.style_catalog.add(
                decision.account, self.parts.admission.program, builtin.style_id, builtin.version,
                builtin.guidance, approved=True, name=builtin.name)
        except sqlite3.IntegrityError:
            # The account already owns a different style under the built-in's name.
            raise ApiError(409, "duplicate_name", STYLE_ERRORS["duplicate_name"][1]) from None
        except Exception:
            raise ApiError(503, "catalog_unavailable", STYLE_ERRORS["catalog_unavailable"][1]) from None
        return {"outcome": "saved",
                "style": {"id": snapshot.style_id, "name": builtin.name, "version": snapshot.version}}

    def select_style(self, principal, project_id, *, style_id, version, instructions=None):
        self._require(principal)
        if not isinstance(project_id, str) or not PROJECT_ID.match(project_id):
            raise ApiError(404, "not_found", "That project is not available.")
        result = self.parts.style_drafts.select_style(
            principal, project_id, style_id=style_id, version=version, instructions=instructions)
        if result.outcome != "selected" or result.project is None:
            raise _style_error(result)
        return {"outcome": "selected", "project": project_view(result.project)}

    # ---------------------------------------------------------------- references
    def intake_reference(self, principal, declared_length, stream):
        self._require(principal)
        try:
            decision = self.parts.admission.evaluate(principal)
        except Exception:
            raise ApiError(401, "no_identity_context", "Sign in to analyze references.") from None
        if not decision.allowed:
            raise ApiError(403, decision.state, decision.guidance)
        scope = DraftScope(self.parts.admission.environment, self.parts.admission.program,
                           decision.account)
        try:
            reference_id = self.parts.references.intake(scope, stream, declared_length)
        except ReferenceError as error:
            status, message = REFERENCE_ERRORS.get(error.reason, (400, "The reference could not be stored."))
            raise ApiError(status, error.reason, error.guidance or message) from None
        return {"outcome": "stored", "reference_id": reference_id}

    def submit_style_draft(self, principal, *, traits, instructions, reference_ids):
        self._require(principal)
        result = self.parts.style_drafts.submit(
            principal, traits=traits, instructions=instructions, reference_ids=reference_ids)
        if result.draft_id is None:
            raise _draft_error(result)
        if result.outcome == "pending" and self.style_dispatch is not None:
            self.style_dispatch(result.draft_id)
        return {"draft_id": result.draft_id, "status": result.to_dict()}

    def style_draft(self, principal, draft_id):
        self._require(principal)
        result = self.parts.style_drafts.status(principal, draft_id)
        if result.outcome == "denied":
            raise _draft_error(result)
        return result.to_dict()

    def approve_style_draft(self, principal, draft_id, version):
        self._require(principal)
        result = self.parts.style_drafts.approve(principal, draft_id, version=version)
        if result.outcome == "denied":
            raise _draft_error(result)
        return result.to_dict()

    def cancel_style_draft(self, principal, draft_id):
        self._require(principal)
        result = self.parts.style_drafts.cancel(principal, draft_id)
        if result.outcome == "denied":
            raise _draft_error(result)
        return result.to_dict()

    def correct_style_draft(self, principal, draft_id, *, version, captions=None, pacing=None):
        self._require(principal)
        result = self.parts.style_drafts.correct(principal, draft_id, version=version,
                                                  captions=captions, pacing=pacing)
        if result.outcome == "denied":
            raise _draft_error(result)
        return result.to_dict()

    def save_style_draft(self, principal, draft_id, version, name):
        self._require(principal)
        result = self.parts.style_drafts.save_style(principal, draft_id, version=version, name=name)
        if result.outcome != "saved" or result.style is None:
            raise _style_error(result)
        style = result.style
        return {"outcome": "saved",
                "style": {"id": style.id, "name": style.name, "version": style.version}}

    def cut(self, principal, project_id, action, *, revision=None, text=None, playback=None,
            selection=None, before=None):
        self._require(principal)
        try:
            if action == "status":
                return self.parts.cuts.status(principal, project_id)
            if action == "history":
                return self.parts.cuts.history(principal, project_id, before=before)
            if action == "batch":
                job_id, replayed = self.parts.cuts.batch(principal, project_id, revision, selection)
                return {"job_id": job_id, "outcome": "replayed" if replayed else "queued"}
            if action == "video":
                return self.parts.cuts.playback(principal, project_id, revision, playback)
            if action == "captions":
                return self.parts.cuts.captions(principal, project_id, revision, playback)
            if action == "approve":
                return {"approval": self.parts.cuts.approve(principal, project_id, revision)}
            if action == "styling-eligibility":
                return {"eligible": True,
                        "approval": self.parts.cuts.styling_eligibility(principal, project_id, revision)}
            if action == "corrections" and (not isinstance(revision, str) or not isinstance(text, str)):
                raise CutError("ambiguous_correction")
            job_id, replayed = self.parts.cuts.request(principal, project_id, revision, text)
            return {"job_id": job_id, "outcome": "replayed" if replayed else "queued"}
        except ProjectError:
            raise ApiError(404, "not_found", "This cut is not available.") from None
        except CutError as error:
            status = {"not_found": 404, "playback_expired": 410, "ambiguous_correction": 422,
                      "unrestorable_span": 422, "cut_not_allowed": 403}.get(error.code, 409)
            raise ApiError(status, error.code, error.message, guidance=error.guidance) from None

    def edit(self, principal, project_id, action, *, revision=None, text=None, consent=False,
             playback=None, visual_endpoint=None, before=None, index=None, width=None, top=None, timing=None,
             asset_name=None, changes=None, option=None, values=None):
        self._require(principal)
        try:
            if action == "status":
                return self.parts.edits.status(principal, project_id)
            if action == "history":
                return self.parts.edits.history(principal, project_id, before=before)
            if action == "timeline":
                return self.parts.edits.timeline(principal, project_id, revision)
            if action == "composition":
                from ..editor_preview import composition
                return composition(self.parts.edits, self.parts.edits._scope(principal, project_id),
                                   revision, asset_name)
            if action == "overlay":
                job_id, replayed = self.parts.edits.overlay(principal, project_id, revision, index, width, top,
                                                           timing=timing)
                return {"job_id": job_id, "outcome": "replayed" if replayed else "queued"}
            if action == "overlay_batch":
                job_id, replayed = self.parts.edits.overlays(principal, project_id, revision, changes)
                return {"job_id": job_id, "outcome": "replayed" if replayed else "queued"}
            if action == "options":
                job_id, replayed = self.parts.edits.editor_options(principal, project_id, revision, option, values)
                return {"job_id": job_id, "outcome": "replayed" if replayed else "queued"}
            if action == "video":
                return self.parts.edits.playback(principal, project_id, revision, playback)
            if action == "approve":
                approval = self.parts.edits.approve(principal, project_id, revision)
                payload = {"approval": approval}
                try:
                    learning = self.parts.learning.status(principal, project_id)
                except (LearningError, ProjectError):
                    learning = None
                if (learning is not None and learning.get("revision") == revision
                        and learning.get("approval_id") == approval["id"]):
                    payload["learning"] = learning
                return payload
            if action == "stills-approve":
                job_id = self.parts.edits.approve_stills(principal, project_id, revision)
                return {"job_id": job_id, "outcome": "render_queued"}
            if action == "stills-reject":
                job_id = self.parts.edits.reject_stills(principal, project_id, revision)
                return {"job_id": job_id, "outcome": "stills_rejected"}
            if action == "learning-prerequisite":
                return self.parts.edits.learning_prerequisite(principal, project_id, revision)
            if action == "master-prerequisite":
                return self.parts.edits.master_prerequisite(principal, project_id, revision)
            if action == "revise":
                if (not isinstance(revision, str) or not isinstance(text, str)
                        or type(consent) is not bool):
                    raise ApiError(400, "invalid_request", "Send a revision, a request and a consent choice.")
                job_id, replayed = self.parts.edits.revise(principal, project_id, revision, text, consent)
                return {"job_id": job_id, "outcome": "replayed" if replayed else "queued"}
            if action != "start":
                raise ApiError(400, "invalid_request", "Unknown edit action.")
            job_id, replayed = self.parts.edits.request(principal, project_id, revision, consent, visual_endpoint)
            return {"job_id": job_id, "outcome": "replayed" if replayed else "queued"}
        except ProjectError:
            raise ApiError(404, "not_found", "This edit preview is not available.") from None
        except EditError as error:
            status = {"not_found": 404, "playback_expired": 410, "edit_not_allowed": 403,
                      "needs_clarification": 422, "unsupported_revision": 422,
                      "revision_egress_not_consented": 422, "provider_decision_invalid": 422,
                      "no_change": 422, "overlay_bounds": 422, "overlay_time": 422, "overlay_overlap": 422,
                      "editor_option_invalid": 422,
                      "interpretation_unavailable": 503, "visual_prep_unavailable": 503}.get(error.code, 409)
            raise ApiError(status, error.code, error.message, guidance=error.guidance) from None

    def stills_sheet(self, principal, project_id, job_id, grant):
        self._require(principal)
        try:
            return self.parts.edits.stills_sheet(principal, project_id, job_id, grant)
        except ProjectError:
            raise ApiError(404, "not_found", "This edit preview is not available.") from None
        except EditError as error:
            status = {"not_found": 404, "playback_expired": 410}.get(error.code, 409)
            raise ApiError(status, error.code, error.message, guidance=error.guidance) from None

    def learning(self, principal, project_id, action, *, revision=None, analysis_id=None,
                 proposal_id=None, base_version=None, preference_scope=None, settings=None, preference_id=None):
        self._require(principal)
        try:
            if action == "status":
                return self.parts.learning.status(principal, project_id)
            if action == "request":
                return self.parts.learning.request(principal, project_id, revision)
            if action == "retry":
                return self.parts.learning.retry(principal, project_id, revision, analysis_id)
            if action == "preferences":
                return self.parts.learning.preferences(principal, project_id)
            if action == "save":
                return self.parts.learning.save_preferences(
                    principal, project_id, proposal_id, base_version, preference_scope, settings)
            if action == "forget":
                return self.parts.learning.forget_preference(principal, project_id, preference_id)
            raise ApiError(400, "invalid_request", "Unknown learning action.")
        except ProjectError:
            raise ApiError(404, "not_found", "This learning review is not available.") from None
        except (LearningError, EditError) as error:
            raise ApiError(404 if error.code == "not_found" else 409, error.code, error.message) from None

    def master(self, principal, project_id, action, *, revision=None, job_id=None):
        self._require(principal)
        try:
            if action == "status":
                return self.parts.masters.status(principal, project_id)
            if action == "start":
                return self.parts.masters.request(principal, project_id, revision)
            if action == "download":
                return self.parts.masters.download(principal, project_id, job_id)
            if action == "export":
                from ..master_export import export_for
                return export_for(self.parts.masters, principal, project_id, job_id)
            raise ApiError(400, "invalid_request", "Unknown master action.")
        except ProjectError:
            raise ApiError(404, "not_found", "This master is not available.") from None
        except (EditError, MasterError) as error:
            status = {"not_found": 404, "edit_not_allowed": 403, "master_policy_unavailable": 503}.get(error.code, 409)
            raise ApiError(status, error.code, error.message) from None

    def delete_preview(self, principal, project_id):
        self._require(principal)
        if not isinstance(project_id, str) or not PROJECT_ID.match(project_id):
            raise ApiError(404, "not_found", "That project is not available.")
        try:
            confirmation = self.parts.projects.delete_confirmation(principal, project_id)
        except ProjectError as error:
            if error.reason == "unknown_project":
                raise ApiError(404, "not_found", "That project is not available.") from None
            raise ApiError(503, "delete_unavailable",
                           "The deletion preview could not be prepared. Try again.") from None
        return {
            "project_id": confirmation.project_id,
            "contents": confirmation.contents,
            "message": confirmation.message,
            "token": confirmation.token,
        }

    def delete_project(self, principal, project_id, contents, token):
        self._require(principal)
        if not isinstance(project_id, str) or not PROJECT_ID.match(project_id):
            raise ApiError(404, "not_found", "That project is not available.")
        if not isinstance(contents, str) or not contents or not isinstance(token, str) or len(token) > 400:
            raise ApiError(400, "invalid_request", "Confirm the deletion preview first.")
        try:
            project = self.parts.projects.open(principal, project_id)
        except ProjectError:
            raise ApiError(404, "not_found", "That project is not available.") from None
        confirmation = DeleteConfirmation(
            account=project.account, program=project.program, project_id=project.id,
            contents=contents, message=DELETE_CONFIRMATION_MESSAGE, project=project, token=token)
        try:
            result = self.parts.projects.delete_project(principal, confirmation)
        except ProjectError as error:
            if error.reason == "unknown_project":
                raise ApiError(404, "not_found", "That project is not available.") from None
            raise ApiError(503, "delete_unavailable",
                           "Deletion could not be completed. Try again.") from None
        payload = {"outcome": result.outcome}
        if result.reason is not None:
            payload["reason"] = result.reason
        if result.guidance is not None:
            payload["guidance"] = result.guidance
        if result.outcome == "stale_confirmation":
            raise ApiError(409, "stale_confirmation",
                           "This project changed since you previewed the deletion.",
                           guidance=result.guidance)
        return payload

    # --------------------------------------------------------------- references
    def references(self):
        return {
            "analysis": {
                "connected": True,
                "message": ("Reference videos you upload are analyzed locally into a style "
                            "proposal you can review. Instagram references are not connected."),
            },
            "routes": [dict(route) for route in REFERENCE_ROUTES],
            "traits": {
                "saved": False,
                "prompt": "What should the style take from these references?",
                "example": "Captions and pacing. Don't copy the creator's music or transitions.",
            },
            "disclosure": ("Choose 3-6 videos. Uploaded references are stored privately and analyzed; "
                           "the style is saved only when you name and save the approved proposal."),
        }

    # ---------------------------------------------------------------- readiness
    def readiness(self):
        checks = []

        def record(name, ok, detail):
            checks.append({"name": name, "ok": bool(ok), "detail": detail})

        try:
            self.parts.database.check()
            record("database", True, "reachable")
        except Exception:
            record("database", False, "not reachable")
        versions = ()
        try:
            versions = self.parts.database.migrations()
        except Exception:
            versions = ()
        record("migrations", SCHEMA_VERSION in versions, f"applied: {', '.join(versions) or 'none'}")
        try:
            policies = self.parts.policies.records(SCOPE_PROGRAM, PROGRAM)
            record("policy", bool(policies), f"program versions: {len(policies)}")
        except Exception:
            record("policy", False, "not readable")
        record("waitlist", self.parts.waitlist.size > 0,
               f"configured addresses: {self.parts.waitlist.size} (read-only file adapter)")
        brand_root = Path(__file__).resolve().parents[2] / "brand"
        missing = [name for name in BRAND_ASSETS if not (brand_root / name).is_file()]
        record("brand_assets", not missing,
               "present" if not missing else f"missing: {', '.join(missing)}")
        try:
            self.parts.outbox.path.parent.stat()
            record("mail_outbox", True, "local outbox directory present (development/staging only)")
        except OSError:
            record("mail_outbox", False, "local outbox directory missing")
        record("production_adapters", False,
               "not implemented: landing waitlist, mail delivery, payment activation, object storage, worker deployment")

        ready = all(item["ok"] for item in checks if item["name"] != "production_adapters")
        return {
            "ready": ready,
            "scope": "local staging foundation; this is not production readiness",
            "production_ready": False,
            "environment": self.config.environment,
            "schema": {"current": SCHEMA_VERSION, "applied": list(versions)},
            "checks": checks,
        }

    # ------------------------------------------------------------------- tools
    @staticmethod
    def _require(principal):
        if not isinstance(principal, Principal):
            raise ApiError(401, "not_signed_in", "Sign in to continue.")

"""The hosted application service: composition, request-shaped operations and public views.

This module owns no policy. Account identity, admission, entitlements, projects and deletion come
from the existing callable cores; here they are composed once, over the durable SQLite adapters, and
exposed as small operations that an HTTP adapter can call. Every operation takes an authenticated
`Principal` (or a session cookie resolved to one) rather than an account id from a request.

`ApiError` is the only failure shape a route returns: a stable code, a short message, optional
guidance. Unexpected exceptions are not turned into success and their text is not returned.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import timezone
from pathlib import Path

from ..access import Access, AccessError, ELIGIBILITY_DENIED, Principal
from ..admission import PRODUCTION, Admission
from ..config import Config
from ..cuts import Cuts, CutError
from ..edits import Edits, EditError, StyleCatalog
from ..learning import Learning, LearningError
from ..style_drafts import InMemoryStyleDrafts, StyleDrafts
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
from ..waitlist import FileWaitlist

MAX_EMAIL_LENGTH = 320
MAX_TOKEN_LENGTH = 200
MAX_COMMAND_LENGTH = 200
MAX_PROJECT_ID_LENGTH = 64
PROJECT_ID = re.compile(r"^[0-9a-f]{32}$")
COMMAND = re.compile(r"^[A-Za-z0-9._:-]{8,200}$")
SESSION_COOKIE = "kembar_session"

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
        "connected": False,
        "selection_only": True,
        "minimum": 3,
        "maximum": 6,
        "note": "Choose files to check the count and size of your selection. Nothing is uploaded or kept.",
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
        "instructions_count": len(project.instructions),
        "results_count": len(project.results),
        "edit_revision": project.edit_revision,
    }


def decision_view(decision):
    return decision.to_dict()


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
    style_catalog: StyleCatalog
    interpreter: object | None
    edits: Edits
    learning: Learning
    style_drafts: StyleDrafts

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
        catalog_store = SqliteStyleCatalog(database)
        style_catalog = StyleCatalog(catalog_store)
        style_drafts = StyleDrafts(InMemoryStyleDrafts(catalog=catalog_store), admission, projects=projects)

        def cut_media(scope, revision):
            manifest = cuts.store.revision(scope, revision)
            if manifest is None:
                raise EditError("cut_unavailable")
            try:
                return cuts.videos.finalized_path(manifest["artifact"]["key"])
            except OSError:
                raise EditError("cut_unavailable") from None

        if interpreter == "from_env":
            from ..edit_interpretation import OpenAIInterpreter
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
        learning_store.bind_edits(edits.store)
        learning = Learning(projects, store=learning_store)
        return cls(config, database, waitlist, access, admission, sessions, policies, master_history,
                   store, entitlements, projects, outbox, cuts, style_catalog, interpreter, edits,
                   learning, style_drafts)


class Application:
    """Request-shaped operations over a composition. Safe to share across request threads."""

    def __init__(self, composition):
        self.parts = composition
        self.config = composition.config
        self.origin = composition.config.origin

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

    def cut(self, principal, project_id, action, *, revision=None, text=None, playback=None):
        self._require(principal)
        try:
            if action == "status":
                return self.parts.cuts.status(principal, project_id)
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
             playback=None):
        self._require(principal)
        try:
            if action == "status":
                return self.parts.edits.status(principal, project_id)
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
            job_id, replayed = self.parts.edits.request(principal, project_id, revision)
            return {"job_id": job_id, "outcome": "replayed" if replayed else "queued"}
        except ProjectError:
            raise ApiError(404, "not_found", "This edit preview is not available.") from None
        except EditError as error:
            status = {"not_found": 404, "playback_expired": 410, "edit_not_allowed": 403,
                      "needs_clarification": 422, "unsupported_revision": 422,
                      "revision_egress_not_consented": 422, "provider_decision_invalid": 422,
                      "no_change": 422, "interpretation_unavailable": 503}.get(error.code, 409)
            raise ApiError(status, error.code, error.message, guidance=error.guidance) from None

    def learning(self, principal, project_id, action, *, revision=None, analysis_id=None):
        self._require(principal)
        try:
            if action == "status":
                return self.parts.learning.status(principal, project_id)
            if action == "request":
                return self.parts.learning.request(principal, project_id, revision)
            if action == "retry":
                return self.parts.learning.retry(principal, project_id, revision, analysis_id)
            raise ApiError(400, "invalid_request", "Unknown learning action.")
        except ProjectError:
            raise ApiError(404, "not_found", "This learning review is not available.") from None
        except (LearningError, EditError) as error:
            raise ApiError(404 if error.code == "not_found" else 409, error.code, error.message) from None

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
                "connected": False,
                "message": "Reference analysis and style proposals are not connected in this build.",
            },
            "routes": [dict(route) for route in REFERENCE_ROUTES],
            "traits": {
                "saved": False,
                "prompt": "What should the style take from these references?",
                "example": "Captions and pacing. Don't copy the creator's music or transitions.",
            },
            "disclosure": ("Choose files to check the count and total size against the reference limits. "
                           "Nothing is uploaded, analysed or saved, and no style is created."),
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

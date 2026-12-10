"""Callable private style drafts and named styles, with a separately composed host worker."""
from __future__ import annotations

from collections.abc import Mapping
import copy
from dataclasses import asdict, dataclass, field, replace
from functools import partial
from importlib import import_module
import re
import secrets
import statistics
from threading import Lock
from time import time
from typing import BinaryIO, ContextManager, Iterable, Protocol
from unicodedata import category, normalize

from .access import Principal
from .admission import AdmissionError, PRODUCTION
from .projects import Project, ProjectError, Projects, StylePin
from .style_analysis import (AnalysisReport, CAPTIONS, PACING, TRAITS, CaptionGuidance,
                             MediaSource, PacingGuidance, TEARDOWN, caption_projection, pacing_projection)

INSTAGRAM = "instagram"
STYLE_REFERENCE = "style_reference"
INSTAGRAM_TARGET = 9
_HANDLE = re.compile(r"[a-zA-Z0-9_](?:[a-zA-Z0-9_.]{0,28}[a-zA-Z0-9_])?")
_REFERENCE_ID = re.compile(r"[a-zA-Z0-9_][a-zA-Z0-9_-]{0,127}")
_TOKEN = re.compile(r"[0-9a-f]{32}")
_STYLE_ID = re.compile(r"style_[0-9a-f]{32}")
_BIDI_CONTROLS = frozenset("\u061c\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069")
_INSTRUCTIONS_LIMIT = 4000


@dataclass(frozen=True)
class DraftScope:
    environment: str
    program: str
    account: str


@dataclass(frozen=True)
class ReferenceObject:
    """A scoped, immutable object record returned by the trusted reference catalog."""
    id: str
    scope: DraftScope
    purpose: str
    validated: bool


class InstagramProvider(Protocol):
    def list_media(self, scope: DraftScope, handle: str) -> Iterable[Mapping]:
        """Return normalized candidates (id, media_type, timestamp) covering the latest dated videos."""

    def open_media(self, scope: DraftScope, handle: str, media_id: str) -> ContextManager[BinaryIO]:
        """Open bounded, private binary media for an id listed for this scope and handle."""


class PrivateReferences(Protocol):
    def resolve(self, scope: DraftScope, reference_id: str) -> ReferenceObject | None:
        """Look up already validated fixture media; never accept bytes, URLs or paths here."""

    def open_media(self, reference: ReferenceObject) -> ContextManager[BinaryIO]:
        """Open the exact validated object, enforcing scope/purpose at access time."""


class Analyzer(Protocol):
    def analyze(self, sources: tuple[MediaSource, ...], traits: tuple[str, ...],
                instructions: str) -> AnalysisReport:
        """Use private input streams to return typed measurements, not source content."""


@dataclass(frozen=True)
class Coverage:
    target: int
    selected: int = 0
    analyzed: int = 0
    captions_analyzed: int | None = None
    pacing_analyzed: int | None = None


@dataclass(frozen=True)
class DraftGuidance:
    captions: CaptionGuidance | None = None
    pacing: PacingGuidance | None = None
    style: dict | None = field(default=None, repr=False)


@dataclass(frozen=True)
class ReferenceCoverage:
    # One-based recency rank for Instagram, or position in the submitted reference list.
    position: int
    captions_measured: bool | None
    pacing_measured: bool | None
    media_unavailable: bool = False


@dataclass(frozen=True)
class DraftStatus:
    outcome: str
    draft_id: str | None = None
    source_kind: str | None = None
    coverage: Coverage | None = None
    draft: DraftGuidance | None = None
    reason: str | None = None
    guidance: str | None = None
    references: tuple[ReferenceCoverage, ...] = ()
    version: str | None = None
    approved: bool = False
    corrected_traits: tuple[str, ...] = ()
    saved: bool = field(default=False, init=False)
    selectable: bool = field(default=False, init=False)

    @property
    def kind(self):
        if self.draft is not None:
            return "style_proposal"
        return "style_draft" if self.draft_id is not None else None

    def to_dict(self):
        """The public status, omitting guidance for unmeasured or unrequested traits."""
        payload = asdict(self)
        payload["kind"] = self.kind
        if payload["draft"] is not None:
            payload["draft"] = {trait: payload["draft"][trait] for trait in TRAITS
                                if payload["draft"].get(trait) is not None}
        return payload


@dataclass(frozen=True)
class SavedStyle:
    """Public catalog entry. The source draft and reference binding are kept separately."""

    id: str
    name: str
    version: str
    guidance: DraftGuidance


@dataclass(frozen=True)
class NamedStyleResult:
    outcome: str
    style: SavedStyle | None = None
    styles: tuple[SavedStyle, ...] = ()
    project: Project | None = None
    reason: str | None = None
    guidance: str | None = None


@dataclass(frozen=True)
class _Job:
    id: str
    scope: DraftScope
    kind: str
    traits: tuple[str, ...]
    instructions: str
    handle: str | None = None
    reference_ids: tuple[str, ...] = ()

    @property
    def target(self):
        return INSTAGRAM_TARGET if self.kind == INSTAGRAM else len(self.reference_ids)

    def status(self, outcome, **kwargs):
        coverage = kwargs.pop("coverage", None)
        if coverage is None:
            coverage = self.coverage()
        version = secrets.token_hex(16) if kwargs.get("draft") is not None else None
        return DraftStatus(outcome, self.id, self.kind, coverage, version=version, **kwargs)

    def coverage(self, selected=0, captions=(), pacing=()):
        return Coverage(self.target, selected, len(set(captions) | set(pacing)),
                        len(captions) if CAPTIONS in self.traits else None,
                        len(pacing) if PACING in self.traits else None)

    def reference_coverage(self, selected, captions, pacing, unavailable):
        return tuple(ReferenceCoverage(index + 1,
                                       index in captions if CAPTIONS in self.traits else None,
                                       index in pacing if PACING in self.traits else None,
                                       index in unavailable)
                     for index in range(selected))


@dataclass(frozen=True)
class _ReferenceSet:
    """The exact ordered selection used for analysis, never part of the public status."""
    kind: str
    ids: tuple[str, ...]
    handle: str | None = None


@dataclass(frozen=True)
class _DraftRecord:
    scope: DraftScope
    view: DraftStatus
    reference_set: _ReferenceSet | None = None


@dataclass(frozen=True)
class _SavedStyleRecord:
    scope: DraftScope
    source_draft_id: str
    view: SavedStyle
    reference_set: _ReferenceSet = field(repr=False)
    name_key: str


class InMemoryStyleDrafts:
    """Process-local draft queue with an optional durable named-catalog port.

    Review, worker transitions and approved saves share one lock. The catalog port stores saved
    identities/history; source media processing is unchanged and still requires explicit adapters.
    """

    def __init__(self, *, catalog=None):
        self._jobs = {}
        self._records = {}
        self._styles = {}
        self._lock = Lock()
        self._catalog = catalog

    def add(self, job):
        with self._lock:
            if job.id in self._records:
                raise ValueError("draft id already exists")
            pending = job.status("pending")
            self._jobs[job.id] = job
            self._records[job.id] = _DraftRecord(job.scope, pending)
            return pending

    def status(self, scope, draft_id):
        with self._lock:
            found = self._records.get(draft_id)
            return found.view if found is not None and found.scope == scope else None

    def pending_ids(self, environment, program):
        with self._lock:
            return tuple(id_ for id_, record in self._records.items()
                         if (record.scope.environment, record.scope.program) == (environment, program)
                         and record.view.outcome == "pending")

    def claim(self, environment, program, draft_id):
        with self._lock:
            found = self._records.get(draft_id)
            if (found is None or (found.scope.environment, found.scope.program) != (environment, program)
                    or found.view.outcome != "pending"):
                return None
            job = self._jobs[draft_id]
            self._records[draft_id] = replace(found, view=replace(found.view, outcome="running"))
            return job

    def cancel(self, scope, draft_id):
        """Cancel a pending/running draft. A running worker finishes its current
        measurement but finish() discards the result; a pending one is dropped."""
        with self._lock:
            found = self._records.get(draft_id)
            if found is None or found.scope != scope:
                return None
            if found.view.outcome not in ("pending", "running"):
                return _denied("not_cancellable", "Only a running analysis can be cancelled.")
            cancelled = DraftStatus("failed", draft_id, found.view.source_kind, found.view.coverage,
                                    None, reason="cancelled",
                                    guidance="The analysis was cancelled. Start again to analyze references.",
                                    references=found.view.references)
            self._records[draft_id] = replace(found, view=cancelled)
            if found.view.outcome == "pending":
                self._jobs.pop(draft_id, None)
            return cancelled

    def finish(self, job, result, reference_set):
        with self._lock:
            found = self._records.get(job.id)
            if found is None or self._jobs.get(job.id) is not job:
                raise ValueError("only the current claim can finish a draft")
            if found.view.outcome == "failed" and found.view.reason == "cancelled":
                del self._jobs[job.id]  # cancelled while running: discard the result
                return
            if found.view.outcome != "running":
                raise ValueError("only the current claim can finish a draft")
            if result.draft is not None:
                if reference_set is None or reference_set.kind != job.kind or not reference_set.ids:
                    raise ValueError("a proposal must be bound to its selected references")
            else:
                reference_set = None
            self._records[job.id] = replace(found, view=result, reference_set=reference_set)
            del self._jobs[job.id]  # only the selected reference binding survives, not the brief

    def review(self, scope, draft_id, version, *, correction=None):
        """Compare and mutate the scoped current result atomically, preserving its reference binding."""
        with self._lock:
            found = self._records.get(draft_id)
            if found is None or found.scope != scope:
                return _unknown_draft()
            view = found.view
            if view.outcome not in ("complete", "partial") or view.draft is None or found.reference_set is None:
                return _denied("not_reviewable", "There is no measured style proposal to review yet.")
            if type(version) is not str or not _TOKEN.fullmatch(version):
                return _denied("invalid_version", "Provide the version of the style proposal you reviewed.")
            if version != view.version:
                return _denied("stale_version", "Review the current style proposal before taking this action.")
            if correction is None:
                updated = replace(view, approved=True)
            else:
                try:
                    correction = _copy_correction(correction)
                except (ValueError, TypeError, OverflowError, AttributeError):
                    return _denied("invalid_correction", "Provide adjusted caption or pacing settings.")
                changes = {}
                for trait in TRAITS:
                    requested = getattr(correction, trait)
                    if requested is None:
                        continue
                    current = getattr(view.draft, trait)
                    if current is None:
                        return _denied("unmeasured_trait", "Only measured traits can be corrected.")
                    if requested != current:
                        changes[trait] = requested
                if not changes:
                    return _denied("unchanged_correction", "Change at least one measured setting to revise the proposal.")
                corrected = tuple(trait for trait in TRAITS if trait in changes or trait in view.corrected_traits)
                updated = replace(view, version=secrets.token_hex(16), approved=False, corrected_traits=corrected,
                                  draft=replace(view.draft, style=_sync_style(view.draft.style, changes), **changes))
            self._records[draft_id] = replace(found, view=updated)
            return updated

    def save_style(self, scope, draft_id, version, name):
        with self._lock:
            display = _style_name(name)
            if self._catalog is not None and display is not None and type(version) is str:
                replay = self._catalog.saved_replay(scope, draft_id, version, display)
                if replay is not None:
                    return NamedStyleResult("saved", style=replay)
            found = self._records.get(draft_id)
            if found is None or found.scope != scope:
                return _style_denied("unknown_draft", "This draft is not available.")
            if display is None:
                return _style_denied("invalid_name", "Enter a name of 1–100 characters without control characters.")
            name_key = normalize("NFKC", normalize("NFKC", display).casefold())
            existing = next((style for style in self._styles.values()
                             if style.scope == scope and style.name_key == name_key), None)
            if (existing is not None and type(version) is str
                    and (existing.source_draft_id, existing.view.version) == (draft_id, version)
                    and existing.view.name == display):
                # A lost reply remains retryable even if the draft has since changed. No new write.
                return NamedStyleResult("saved", style=existing.view)

            view = found.view
            if (not view.approved or view.draft is None or found.reference_set is None
                    or type(version) is not str or version != view.version):
                return _style_denied("approval_required", "Review and approve the current style proposal.")
            if existing is not None:
                return _style_denied("duplicate_name", "Choose another name for this style.")

            if self._catalog is not None:
                return self._catalog.save_approved(scope, draft_id, version, display, view.draft)

            id_ = "style_" + secrets.token_hex(16)
            if id_ in self._styles:
                raise ValueError("style id already exists")
            saved = SavedStyle(id_, display, view.version, view.draft)
            result = NamedStyleResult("saved", style=saved)
            self._styles[id_] = _SavedStyleRecord(scope, draft_id, saved, found.reference_set, name_key)
            return result

    def list_styles(self, scope):
        if self._catalog is not None:
            return self._catalog.list_styles(scope)
        with self._lock:
            return NamedStyleResult("listed", styles=tuple(style.view for style in self._styles.values()
                                                         if style.scope == scope))

    def select_style(self, scope, style_id, version, instructions, pin_project):
        if self._catalog is not None:
            if type(version) is not str:
                return _style_denied("stale_version", "Reload saved styles and review the version before selecting it.")
            return self._catalog.select_style(scope, style_id, version, instructions, pin_project)
        # Catalog lock before project publication fence; no project operation acquires this lock.
        with self._lock:
            saved = self._styles.get(style_id)
            if saved is None or saved.scope != scope:
                return _unknown_style()
            if type(version) is not str or version != saved.view.version:
                return _style_denied("stale_version", "Reload saved styles and review the version before selecting it.")
            if instructions is not None and (type(instructions) is not str or len(instructions) > _INSTRUCTIONS_LIMIT):
                return _style_denied("invalid_instructions",
                                     "Enter up to 4,000 characters of video instructions or leave them out.")
            pin = StylePin(saved.view.id, saved.view.version, instructions)
            return NamedStyleResult("selected", project=pin_project(pin))


def _style_name(value):
    if type(value) is not str or any(char in _BIDI_CONTROLS or category(char) in ("Cc", "Cs") for char in value):
        return None
    value = normalize("NFC", value.strip())
    # A joiner or combining mark may be meaningful in a name but cannot be its only content.
    return value if len(value) <= 100 and any(category(char)[0] not in "CMZ" for char in value) else None


def _style_denied(reason, guidance):
    return NamedStyleResult("denied", reason=reason, guidance=guidance)


def _unknown_style():
    return _style_denied("unknown_style", "This style is not available. Reload saved styles and choose one.")


def _denied(reason, guidance):
    return DraftStatus("denied", reason=reason, guidance=guidance)


def _unknown_draft():
    return _denied("unknown_draft", "This draft is not available.")


def _sync_style(style, changes):
    """Deep-copy a measured style and apply typed caption/pacing corrections to it."""
    if type(style) is not dict:
        return style
    synced = copy.deepcopy(style)
    cap = changes.get(CAPTIONS)
    if cap is not None:
        if cap.present is False:
            synced["captions"] = {"present": False}
        else:
            existing = synced.get("captions") if isinstance(synced.get("captions"), dict) else {}
            merged_cap = dict(existing)
            merged_cap.update({
                "present": cap.present,
                "y_pct": cap.y_pct,
                "size_pct": cap.size_pct,
                "words_per_caption": cap.words_per_caption,
                "lines": cap.lines,
                "case": cap.case,
            })
            synced["captions"] = merged_cap
    pace = changes.get(PACING)
    if pace is not None:
        synced["pacing"] = {"cuts_per_min": pace.cuts_per_min}
        motion = synced.get("motion")
        if isinstance(motion, dict):
            motion["cuts_per_min"] = pace.cuts_per_min
    return synced


def _copy_correction(correction):
    captions, pacing = correction.captions, correction.pacing
    if (captions is None and pacing is None
            or captions is not None and type(captions) is not CaptionGuidance
            or pacing is not None and type(pacing) is not PacingGuidance):
        raise ValueError("expected a typed guidance correction")
    # Copy and revalidate values before retaining them in the store.
    captions = replace(captions) if captions is not None else None
    pacing = replace(pacing) if pacing is not None else None
    if captions is not None and captions.present and (
            captions.words_per_caption.bit_length() > 53 or captions.lines.bit_length() > 53):
        raise ValueError("caption counts must fit in a JSON safe integer")
    return DraftGuidance(captions, pacing)


def _reference(port, scope, reference_id):
    ref = port.resolve(scope, reference_id)
    if (type(ref) is not ReferenceObject or ref.id != reference_id or ref.scope != scope
            or ref.purpose != STYLE_REFERENCE or ref.validated is not True):
        raise ValueError("reference unavailable")
    return ref


class StyleDrafts:
    """Public callable boundary. The host passes a verified Principal, never request identity fields."""

    def __init__(self, store, admission, *, private_references: PrivateReferences | None = None,
                 projects: Projects | None = None):
        if projects is not None and projects._admission is not admission:
            raise ValueError("style selection must share the same Admission instance as Projects")
        self._store, self._admission = store, admission
        self._environment, self._program = admission.environment, admission.program
        self._references = private_references if self._environment != PRODUCTION else None
        self._projects = projects

    def _scope(self, account):
        return DraftScope(self._environment, self._program, account)

    def _account_scope(self, principal):
        if (not isinstance(principal, Principal) or type(principal.account) is not str
                or type(principal.address) is not str):
            return None
        account = self._admission.accounts.by_id(principal.account)
        return self._scope(account.id) if account is not None and account.address == principal.address else None

    def submit(self, principal, *, traits, instructions, instagram_handle=None, reference_ids=None):
        try:
            decision = self._admission.evaluate(principal)
        except AdmissionError:
            return _denied("no_identity_context", "Sign in to request a style draft.")
        except Exception:
            return _denied("draft_unavailable", "Retry when the draft service is available.")
        if not decision.allowed:
            return _denied(decision.state, decision.guidance)
        traits = tuple(traits) if type(traits) in (tuple, list) and len(traits) <= len(TRAITS) else ()
        if (not 1 <= len(traits) <= len(TRAITS) or any(type(trait) is not str or trait not in TRAITS for trait in traits)
                or len(set(traits)) != len(traits)):
            return _denied("invalid_traits", "Select captions, pacing, or both.")
        if type(instructions) is not str or not instructions.strip() or len(instructions) > _INSTRUCTIONS_LIMIT:
            return _denied("invalid_instructions", "Describe what to study in 1–4,000 characters of plain text.")
        if (instagram_handle is None) == (reference_ids is None):
            return _denied("invalid_source", "Choose one source for the draft.")

        scope = self._scope(decision.account)
        if instagram_handle is not None:
            if type(instagram_handle) is not str:
                return _denied("invalid_handle", "Enter an Instagram handle, not a link.")
            handle = instagram_handle.strip()
            handle = handle[1:] if handle.startswith("@") else handle
            if not _HANDLE.fullmatch(handle) or ".." in handle:
                return _denied("invalid_handle", "Enter an Instagram handle, not a link.")
            job = _Job(secrets.token_hex(16), scope, INSTAGRAM, traits, instructions, handle.lower())
        else:
            if self._references is None:
                return _denied("reference_route_unavailable", "Private reference intake is unavailable.")
            reference_ids = (tuple(reference_ids) if type(reference_ids) in (tuple, list)
                             and len(reference_ids) <= 6 else ())
            if (not 3 <= len(reference_ids) <= 6
                    or any(type(id_) is not str or not _REFERENCE_ID.fullmatch(id_) for id_ in reference_ids)
                    or len(set(reference_ids)) != len(reference_ids)):
                return _denied("invalid_references", "Choose 3–6 distinct validated references.")
            try:
                for ref_id in reference_ids:
                    _reference(self._references, scope, ref_id)
            except Exception:
                return _denied("invalid_references", "Choose 3–6 distinct validated references.")
            job = _Job(secrets.token_hex(16), scope, STYLE_REFERENCE, traits, instructions,
                       reference_ids=reference_ids)
        try:
            return self._store.add(job)
        except Exception:
            return _denied("draft_unavailable", "Retry when the draft service is available.")

    def status(self, principal, draft_id):
        try:
            scope = self._account_scope(principal)
            if scope is None:
                return _denied("no_identity_context", "Sign in to see a style draft.")
            status = (self._store.status(scope, draft_id)
                      if type(draft_id) is str and _TOKEN.fullmatch(draft_id) else None)
            return status if status is not None else _unknown_draft()
        except Exception:
            return _denied("draft_unavailable", "Retry when the draft service is available.")

    def _review(self, principal, draft_id, version, *, correction=None):
        try:
            scope = self._account_scope(principal)
            if scope is None:
                return _denied("no_identity_context", "Sign in to review your style proposal.")
            if type(draft_id) is not str or not _TOKEN.fullmatch(draft_id):
                return _unknown_draft()
            return self._store.review(scope, draft_id, version, correction=correction)
        except Exception:
            return _denied("draft_unavailable", "Retry when the draft service is available.")

    def approve(self, principal, draft_id, *, version):
        """Approve only the exact current proposal. Approval does not save a named style."""
        return self._review(principal, draft_id, version)

    def cancel(self, principal, draft_id):
        """Cancel a pending/running analysis; the worker discards its result."""
        scope = self._account_scope(principal)
        if scope is None:
            return _denied("no_identity_context", "Sign in to request a style draft.")
        result = self._store.cancel(scope, draft_id)
        return result if result is not None else _unknown_draft()

    def correct(self, principal, draft_id, *, version, captions: CaptionGuidance | None = None,
                pacing: PacingGuidance | None = None):
        """Apply typed creator overrides without re-analyzing references or changing measured coverage."""
        return self._review(principal, draft_id, version, correction=DraftGuidance(captions, pacing))

    def save_style(self, principal, draft_id, *, version, name):
        """Save the exact current approved proposal under an explicit name."""
        try:
            decision = self._admission.evaluate(principal)
            if not decision.allowed:
                return _style_denied(decision.state, decision.guidance)
            if type(draft_id) is not str or not _TOKEN.fullmatch(draft_id):
                return _style_denied("unknown_draft", "This draft is not available.")
            return self._store.save_style(self._scope(decision.account), draft_id, version, name)
        except AdmissionError:
            return _style_denied("no_identity_context", "Sign in to save a style.")
        except Exception:
            return _style_denied("catalog_unavailable", "Reload saved styles or retry the same save.")

    def list_styles(self, principal):
        """Read the public catalog for the verified account, program and environment."""
        try:
            scope = self._account_scope(principal)
            if scope is None:
                return _style_denied("no_identity_context", "Sign in to see your saved styles.")
            return self._store.list_styles(scope)
        except Exception:
            return _style_denied("catalog_unavailable", "Retry when saved styles are available.")

    def select_style(self, principal, project_id, *, style_id, version, instructions=None):
        """Pin the explicit saved version without reopening its source media."""
        try:
            decision = self._admission.evaluate(principal)
            if not decision.allowed:
                return _style_denied(decision.state, decision.guidance)
            if type(style_id) is not str or not _STYLE_ID.fullmatch(style_id):
                return _unknown_style()
            if self._projects is None:
                return _style_denied("selection_unavailable", "Open the project and retry when selection is available.")
            pin_project = partial(self._projects._pin_style, principal, project_id)
            return self._store.select_style(self._scope(decision.account), style_id, version, instructions, pin_project)
        except AdmissionError:
            return _style_denied("no_identity_context", "Sign in to select a style.")
        except ProjectError as error:
            return _style_denied(error.reason, error.message)
        except Exception:
            return _style_denied("selection_unavailable", "Open the project to check its style, then retry selection.")


class StyleDraftWorker:
    """Host-only pull and process boundary. Never bind these methods to a creator endpoint."""

    def __init__(self, store, admission, analyzer: Analyzer, *, instagram: InstagramProvider | None = None,
                 private_references: PrivateReferences | None = None):
        self._store, self._analyzer = store, analyzer
        self._environment, self._program = admission.environment, admission.program
        self._instagram = instagram
        self._references = private_references if self._environment != PRODUCTION else None

    def pending_ids(self):
        return self._store.pending_ids(self._environment, self._program)

    def run(self, draft_id):
        """Claim once and process; return False if somebody else owns it or it isn't pending."""
        if type(draft_id) is not str or not _TOKEN.fullmatch(draft_id):
            return False
        job = self._store.claim(self._environment, self._program, draft_id)
        if job is None:
            return False
        try:
            sources, listing_complete, reference_set = self._sources(job)
        except (Exception, SystemExit):
            sources, listing_complete, reference_set = None, False, None
        self._store.finish(job, self._process(job, sources, listing_complete), reference_set)
        return True

    def _open_reference(self, scope, ref_id):
        return self._references.open_media(_reference(self._references, scope, ref_id))

    def _sources(self, job):
        if job.kind == STYLE_REFERENCE and self._references is not None:
            # Resolve again at read time; stale grants to private media never authorize opening it.
            sources = tuple(partial(self._open_reference, job.scope, id_) for id_ in job.reference_ids)
            return sources, True, _ReferenceSet(job.kind, job.reference_ids)
        if job.kind == INSTAGRAM and self._instagram is not None:
            videos, listing_complete = [], True
            cutoff = time()
            try:
                for row in self._instagram.list_media(job.scope, job.handle):
                    if isinstance(row, Mapping) and row.get("media_type") in ("VIDEO", "REEL"):
                        ts = row.get("timestamp")
                        media_id = row.get("id")
                        if (type(ts) in (int, float) and 0 < ts <= cutoff
                                and isinstance(media_id, str) and media_id.strip()):
                            candidate = {"id": media_id, "timestamp": ts}
                            for field_name in ("view_count", "like_count"):
                                reach_value = row.get(field_name)
                                if type(reach_value) in (int, float):
                                    candidate[field_name] = reach_value
                            duration = row.get("duration")
                            if type(duration) in (int, float):
                                candidate["duration"] = duration
                            videos.append(candidate)
            except Exception:
                listing_complete = False
            fetch_mod = import_module(f"{TEARDOWN}.fetch")
            reaches = []
            for candidate in videos:
                reach = candidate.get("view_count") or candidate.get("like_count") or 0
                if type(reach) in (int, float) and reach > 0:
                    reaches.append(reach)
            if reaches:
                median_reach = statistics.median(reaches)
                pick_videos, by_id = [], {}
                for candidate in videos:
                    reach = candidate.get("view_count") or candidate.get("like_count") or 0
                    existing = by_id.get(candidate["id"])
                    if existing is None:
                        by_id[candidate["id"]] = candidate
                        pick_videos.append(candidate)
                    elif type(reach) in (int, float) and reach > (
                            existing.get("view_count") or existing.get("like_count") or 0):
                        by_id[candidate["id"]] = candidate
                        pick_videos[pick_videos.index(existing)] = candidate
                top, control, spare = fetch_mod.pick(pick_videos, median_reach, 5, 2, 2)
                picked = list(top) + list(control) + list(spare)
                ids = tuple(row["id"] for row in picked
                            if isinstance(row, Mapping) and isinstance(row.get("id"), str))
            else:
                ids = tuple(row["id"] for row in fetch_mod.recent_ig_videos(videos, job.target))
            sources = tuple(partial(self._instagram.open_media, job.scope, job.handle, id_) for id_ in ids)
            return (sources if sources or listing_complete else None), listing_complete, _ReferenceSet(
                job.kind, ids, job.handle)
        return None, False, None

    def _next_step(self, job):
        if job.kind == INSTAGRAM:
            if self._references is not None:
                return "Try 3–6 validated private references instead, or retry Instagram later."
            return "Retry Instagram later. Private references are an alternative when that route is enabled."
        return "Try again with readable, validated private references."

    @staticmethod
    def _trait(job, trait, guide, expected, indices, selected):
        if trait not in job.traits or type(guide) is not expected or type(indices) is not tuple or not indices:
            return None, ()
        if any(type(index) is not int or not 0 <= index < selected for index in indices):
            return None, ()
        return guide, tuple(set(indices))

    @staticmethod
    def _index_set(indices, selected):
        """Validated index tuple as _trait checks it, or None when the tuple itself is invalid."""
        if type(indices) is not tuple:
            return None
        if any(type(index) is not int or not 0 <= index < selected for index in indices):
            return None
        return tuple(set(indices))

    def _process(self, job, sources, listing_complete):
        if sources is None:
            return job.status("failed", reason="source_unavailable", guidance=self._next_step(job))
        if not sources:
            return job.status("failed", reason="no_dated_videos", guidance=self._next_step(job))

        selected = len(sources)
        report = None
        try:
            report = self._analyzer.analyze(sources, job.traits, job.instructions)
            if type(report) is not AnalysisReport:
                raise ValueError("expected a typed analysis report")
        except (Exception, SystemExit):
            report = None

        if report is not None and isinstance(report.style, dict) and report.style:
            measured = self._index_set(report.measured_indices, selected)
            caption_set = self._index_set(report.caption_indices, selected)
            pacing_set = self._index_set(report.pacing_indices, selected)
            captions_proj = caption_projection(report.style)
            if captions_proj is None and type(report.captions) is CaptionGuidance:
                captions_proj = report.captions
            pacing_proj = pacing_projection(report.style)
            if pacing_proj is None and type(report.pacing) is PacingGuidance:
                pacing_proj = report.pacing

            def _keep(projection, specific):
                if specific is None:
                    return None
                if specific or measured:
                    return projection
                return None

            captions = _keep(captions_proj, caption_set)
            pacing = _keep(pacing_proj, pacing_set)
            caption_idx = caption_set or ()
            pacing_idx = pacing_set or ()
            analyzed = set(measured) if measured else set(caption_idx) | set(pacing_idx)
            unavailable = ()
            if type(report.unavailable_indices) is tuple:
                unavailable = tuple(i for i in report.unavailable_indices
                                    if type(i) is int and 0 <= i < selected
                                    and i not in caption_idx and i not in pacing_idx)
            draft_style = copy.deepcopy(report.style)
        else:
            captions, pacing, caption_idx, pacing_idx, unavailable = None, None, (), (), ()
            if report is not None:
                captions, caption_idx = self._trait(
                    job, CAPTIONS, report.captions, CaptionGuidance, report.caption_indices, selected)
                pacing, pacing_idx = self._trait(
                    job, PACING, report.pacing, PacingGuidance, report.pacing_indices, selected)
                if type(report.unavailable_indices) is tuple:
                    unavailable = tuple(i for i in report.unavailable_indices
                                        if type(i) is int and 0 <= i < selected
                                        and i not in caption_idx and i not in pacing_idx)
            analyzed = set(caption_idx) | set(pacing_idx)
            draft_style = None
        coverage = Coverage(selected, selected, len(analyzed),
                            len(caption_idx) if CAPTIONS in job.traits else None,
                            len(pacing_idx) if PACING in job.traits else None)
        references = job.reference_coverage(selected, caption_idx, pacing_idx, unavailable)
        if not analyzed:
            return job.status("failed", coverage=coverage, references=references, reason="no_measurements",
                              guidance=self._next_step(job))
        draft = DraftGuidance(captions, pacing, style=draft_style)
        if listing_complete and selected > 0 and len(analyzed) == selected:
            return job.status("complete", coverage=coverage, references=references, draft=draft)
        return job.status("partial", coverage=coverage, references=references, draft=draft,
                          reason="incomplete_coverage" if listing_complete else "listing_incomplete",
                          guidance=self._next_step(job))

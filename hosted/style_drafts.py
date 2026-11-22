"""Callable private style-draft intake/status and a separately composed host worker."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass, replace
from functools import partial
from importlib import import_module
import re
import secrets
from threading import Lock
from time import time
from typing import BinaryIO, ContextManager, Iterable, Protocol

from .access import Principal
from .admission import AdmissionError, PRODUCTION
from .style_analysis import (AnalysisReport, CAPTIONS, PACING, TRAITS, CaptionGuidance,
                             MediaSource, PacingGuidance, TEARDOWN)

INSTAGRAM = "instagram"
STYLE_REFERENCE = "style_reference"
INSTAGRAM_TARGET = 12
_HANDLE = re.compile(r"[a-zA-Z0-9_](?:[a-zA-Z0-9_.]{0,28}[a-zA-Z0-9_])?")
_REFERENCE_ID = re.compile(r"[a-zA-Z0-9_][a-zA-Z0-9_-]{0,127}")
_DRAFT_ID = re.compile(r"[0-9a-f]{32}")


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

    def to_dict(self):
        """The public status, omitting guidance for unmeasured or unrequested traits."""
        payload = asdict(self)
        if payload["draft"] is not None:
            payload["draft"] = {trait: value for trait, value in payload["draft"].items() if value is not None}
        return payload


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
        return DraftStatus(outcome, self.id, self.kind, coverage, **kwargs)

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


class InMemoryStyleDrafts:
    """Process-local queue/store. Only the host exposes inventory, claim or completion."""

    def __init__(self):
        self._jobs = {}
        self._statuses = {}
        self._lock = Lock()

    def add(self, job):
        with self._lock:
            if job.id in self._statuses:
                raise ValueError("draft id already exists")
            pending = job.status("pending")
            self._jobs[job.id] = job
            self._statuses[job.id] = (job.scope, pending)
            return pending

    def status(self, scope, draft_id):
        with self._lock:
            found = self._statuses.get(draft_id)
            return found[1] if found is not None and found[0] == scope else None

    def pending_ids(self, environment, program):
        with self._lock:
            return tuple(id_ for id_, (scope, view) in self._statuses.items()
                         if (scope.environment, scope.program) == (environment, program) and view.outcome == "pending")

    def claim(self, environment, program, draft_id):
        with self._lock:
            found = self._statuses.get(draft_id)
            if (found is None or (found[0].environment, found[0].program) != (environment, program)
                    or found[1].outcome != "pending"):
                return None
            job = self._jobs[draft_id]
            self._statuses[draft_id] = (job.scope, replace(found[1], outcome="running"))
            return job

    def finish(self, job, result):
        with self._lock:
            if self._jobs.get(job.id) is not job or self._statuses[job.id][1].outcome != "running":
                raise ValueError("only the current claim can finish a draft")
            self._statuses[job.id] = (job.scope, result)
            del self._jobs[job.id]  # terminal status does not need briefs or source identifiers


def _denied(reason, guidance):
    return DraftStatus("denied", reason=reason, guidance=guidance)


def _reference(port, scope, reference_id):
    ref = port.resolve(scope, reference_id)
    if (type(ref) is not ReferenceObject or ref.id != reference_id or ref.scope != scope
            or ref.purpose != STYLE_REFERENCE or ref.validated is not True):
        raise ValueError("reference unavailable")
    return ref


class StyleDrafts:
    """Public callable boundary. The host passes a verified Principal, never request identity fields."""

    def __init__(self, store, admission, *, private_references: PrivateReferences | None = None):
        self._store, self._admission = store, admission
        self._environment, self._program = admission.environment, admission.program
        self._references = private_references if self._environment != PRODUCTION else None

    def _scope(self, account):
        return DraftScope(self._environment, self._program, account)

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
        if type(instructions) is not str or not instructions.strip() or len(instructions) > 4000:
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
            account = self._admission.accounts.by_id(principal.account) if isinstance(principal, Principal) else None
            if account is None or account.address != principal.address:
                return _denied("no_identity_context", "Sign in to see a style draft.")
            status = (self._store.status(self._scope(account.id), draft_id)
                      if type(draft_id) is str and _DRAFT_ID.fullmatch(draft_id) else None)
            return status if status is not None else _denied("unknown_draft", "This draft is not available.")
        except Exception:
            return _denied("draft_unavailable", "Retry when the draft service is available.")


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
        if type(draft_id) is not str or not _DRAFT_ID.fullmatch(draft_id):
            return False
        job = self._store.claim(self._environment, self._program, draft_id)
        if job is None:
            return False
        self._store.finish(job, self._process(job))
        return True

    def _open_reference(self, scope, ref_id):
        return self._references.open_media(_reference(self._references, scope, ref_id))

    def _sources(self, job):
        if job.kind == STYLE_REFERENCE and self._references is not None:
            # Resolve again at read time; stale grants to private media never authorize opening it.
            return tuple(partial(self._open_reference, job.scope, id_) for id_ in job.reference_ids), True
        if job.kind == INSTAGRAM and self._instagram is not None:
            videos, listing_complete = [], True
            cutoff = time()
            try:
                for row in self._instagram.list_media(job.scope, job.handle):
                    if isinstance(row, Mapping) and row.get("media_type") in ("VIDEO", "REEL"):
                        ts = row.get("timestamp")
                        if type(ts) in (int, float) and 0 < ts <= cutoff:
                            videos.append({"id": row.get("id"), "timestamp": ts})
            except Exception:
                listing_complete = False
            select = import_module(f"{TEARDOWN}.fetch").recent_ig_videos
            sources = tuple(partial(self._instagram.open_media, job.scope, job.handle, row["id"])
                            for row in select(videos, job.target))
            return (sources if sources or listing_complete else None), listing_complete
        return None, False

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

    def _process(self, job):
        try:
            sources, listing_complete = self._sources(job)
        except (Exception, SystemExit):
            sources, listing_complete = None, False
        if sources is None:
            return job.status("failed", reason="source_unavailable", guidance=self._next_step(job))
        if not sources:
            return job.status("failed", reason="no_dated_videos", guidance=self._next_step(job))

        selected = len(sources)
        unavailable = ()
        try:
            report = self._analyzer.analyze(sources, job.traits, job.instructions)
            if type(report) is not AnalysisReport:
                raise ValueError("expected a typed analysis report")
            captions, ci = self._trait(job, CAPTIONS, report.captions, CaptionGuidance, report.caption_indices, selected)
            pacing, pi = self._trait(job, PACING, report.pacing, PacingGuidance, report.pacing_indices, selected)
            if type(report.unavailable_indices) is tuple:
                unavailable = tuple(i for i in report.unavailable_indices
                                    if type(i) is int and 0 <= i < selected and i not in ci and i not in pi)
        except (Exception, SystemExit):
            captions, pacing, ci, pi = None, None, (), ()
        coverage = job.coverage(selected, ci, pi)
        references = job.reference_coverage(selected, ci, pi, unavailable)
        if not coverage.analyzed:
            return job.status("failed", coverage=coverage, references=references, reason="no_measurements",
                              guidance=self._next_step(job))
        draft = DraftGuidance(captions, pacing)
        if listing_complete and all(count == job.target for count in (coverage.captions_analyzed, coverage.pacing_analyzed)
                                    if count is not None):
            return job.status("complete", coverage=coverage, references=references, draft=draft)
        return job.status("partial", coverage=coverage, references=references, draft=draft,
                          reason="incomplete_coverage" if listing_complete else "listing_incomplete",
                          guidance=self._next_step(job))

"""Private styled-preview review: revision-bound edit jobs, manifest validation and playback.

This module is the trusted boundary for Story 4.1. It owns no engine code: the cooked. planner and
renderer stay untouched and are reached only through the hosted worker adapter. Every command and
every media read is scoped from an authenticated Principal through Projects, and every published
preview carries immutable cut/style provenance inside a validated manifest. A preview is never an
approval, never consumes the master allowance, and never writes a saved style.
"""
from __future__ import annotations

import copy
import hashlib
import hmac
import json
import os
import re
import secrets
import tempfile
from dataclasses import asdict, dataclass, is_dataclass
from pathlib import Path

from .uploads import CHUNK_BYTES, MAX_BYTES, edit_objects

CONTRACT = 1
ID = re.compile(r"[0-9a-f]{32}")
DIGEST = re.compile(r"[0-9a-f]{64}")
KEY = re.compile(r"[0-9a-f]{64}")
TEXT = re.compile(r"[^\x00-\x1f]+")
JOB_FIELDS = ("id", "project_id", "account", "program", "cut_revision", "style_pin",
              "guidance_digest", "instructions_digest", "attempt", "lease")
# The closed vocabulary an interpreter may propose. A model never decides identity or policy: it
# names one action; the trusted application maps it to a target and validates the result.
ACTIONS = frozenset(("caption_size_up", "captions_hide", "caption_words_down",
                     "zoom_off", "cards_more", "cards_fewer",
                     "music_on", "music_off", "sfx_off", "sfx_on"))
ACTION_TARGET = {action: target for target, names in {
    "captions": ("caption_size_up", "captions_hide", "caption_words_down"),
    "visuals": ("zoom_off", "cards_more", "cards_fewer"),
    "music": ("music_on", "music_off"),
    "sound": ("sfx_off", "sfx_on"),
}.items() for action in names}
TARGETS = frozenset(("captions", "visuals", "music", "sound"))
# Initial 4.1 jobs carry NULL for these, so their binding stays byte-for-byte the original one and
# stored manifests remain valid. Revision attempts add immutable decision identity.
REVISION_FIELDS = ("parent", "target", "request_digest", "decision_digest", "model", "prompt_sha256")
PROVENANCE = frozenset((
    "engine_commit", "engine_sha256", "dependency_lock_sha256", "runtime", "ffmpeg", "ffprobe",
    "renderer", "aspect", "captions", "cards", "zooms", "sfx", "music", "style_id", "style_version",
    "guidance_digest", "instructions_digest", "cut_revision", "cut_sha256", "plan_sha256",
))
DIGEST_FIELDS = frozenset(("engine_sha256", "dependency_lock_sha256", "plan_sha256",
                           "guidance_digest", "instructions_digest", "cut_sha256"))
MANIFEST_FIELDS = frozenset((
    "binding", "cut_revision", "cut_sha256", "cut_bytes", "plan_sha256", "style_id", "style_version",
    "guidance_digest", "instructions_digest", "video_s", "provenance", "verification", "artifact",
    "captions", "cards", "zooms", "sfx", "music", "aspect",
))
# A revision manifest extends the 4.1 shape; every earlier manifest stays exactly as it was.
REVISION_MANIFEST_FIELDS = frozenset((
    "parent", "target", "request_digest", "operation", "decision_digest", "model",
    "prompt_sha256", "detail", "applied_operations",
))
DETAIL_FIELDS = frozenset(("captions", "visuals", "music", "sound"))
REVISION_PROVENANCE = frozenset(("interpreter_model", "prompt_sha256", "decision_digest", "parent"))
PLAYBACK_SECONDS = 600
REVISION_GUIDANCE = (
    "Ask for one change in plain English or Indonesian, for example: make the captions bigger, "
    "hide captions, no zoom, more cards, add music, no music, or matikan efek suara. Your words "
    "are sent for interpretation only after you consent, and the interpreter may ask a question "
    "or decline instead of changing the preview."
)

MESSAGES = {
    "not_found": "This edit preview is not available.",
    "edit_not_allowed": "Your account is not currently admitted to start styling.",
    "cut_not_approved": "Approve the current draft before styling.",
    "stale_revision": "The cut or edit has changed. Reload and review the current revision; a changed cut needs regenerated styling.",
    "cut_in_progress": "Wait for the current cut request to finish before styling.",
    "cut_unavailable": "The approved cut is unavailable. Reload the draft and try again.",
    "edit_in_progress": "Wait for the current styling request to finish.",
    "edit_not_approved": "Review and approve the current edit preview before continuing.",
    "style_not_selected": "Select an approved named style for this project before styling.",
    "style_not_approved": "Approve the current version of the named style before styling.",
    "style_stale_version": "Reload your saved styles and select the current version before styling.",
    "style_foreign": "Select a named style saved by your own account before styling.",
    "style_unavailable": "The saved style catalog is unavailable. Reload saved styles and select the named style again.",
    "playback_expired": "This playback link expired. Refresh the preview to continue.",
    "queue_expired": "No worker picked up this styling request in time. Submit it again.",
    "lease_expired": "The styling attempt expired and is being retried.",
    "processing_failed": "The styled preview could not be rendered or verified. No new preview was published.",
    "attempts_exhausted": "Styling did not finish. Try again.",
    "needs_clarification": "The interpreter needs one more detail before it can change the preview.",
    "unsupported_revision": "That change is not available for this preview.",
    "revision_egress_not_consented": "Your request was not sent anywhere: interpretation needs your consent.",
    "interpretation_unavailable": "Request interpretation is not configured here. Nothing was changed.",
    "provider_decision_invalid": "The interpretation could not be validated. Nothing was changed.",
    "no_change": "That request would not change the current preview.",
}

REVISION_GUIDANCE_BY_CODE = {
    "needs_clarification": "Name one aspect to change: captions, visuals, music or sound effects.",
    "unsupported_revision": "Ask only about captions, visuals, music or sound effects.",
    "revision_egress_not_consented": "Turn on consent for this request, then send it again. Without it, your words are never sent to a model.",
    "interpretation_unavailable": "Ask the workspace operator to configure an interpreter. You can keep reviewing the current preview.",
    "provider_decision_invalid": "Rephrase the request, or name one of captions, visuals, music or sound effects.",
    "no_change": "The named trait already has that value; ask for a different change.",
}

# Named refusals that tell the creator whether to select or approve the named style.
STYLE_RECOVERY = frozenset(("style_not_selected", "style_not_approved", "style_stale_version",
                            "style_foreign", "style_unavailable"))


class EditError(Exception):
    """A named refusal. `guidance` is short recovery text; no media, paths or secrets travel in it."""

    def __init__(self, code, *, detail=None, guidance=None):
        super().__init__(code)
        self.code = code
        self.message = MESSAGES[code] + (" " + detail if detail else "")
        self.guidance = guidance or STYLE_GUIDANCE.get(code) or REVISION_GUIDANCE_BY_CODE.get(code)


STYLE_GUIDANCE = {
    "style_not_selected": "Open the project and select an approved named style, then approve the cut.",
    "style_not_approved": "Open saved styles, approve the current version of that named style, then select it again.",
    "style_stale_version": "Reload saved styles and select the current approved version of that named style.",
    "style_foreign": "Select a named style saved under your own account and approve its current version.",
    "style_unavailable": "Reload saved styles and select the named style again.",
}


def binding(job):
    """Immutable identity of one attempt. A worker result bound to anything else is refused.

    Initial styling keeps the original 4.1 binding so stored manifests stay reviewable. A revision
    adds its parent and decision identity, which also separates its operation from a first preview.
    """
    out = {"version": CONTRACT, "operation": "revision" if job.get("parent") else "styled_preview",
           **{key: job[key] for key in JOB_FIELDS}}
    if job.get("parent") is not None:
        out.update({key: job.get(key) for key in REVISION_FIELDS})
    return out


def file_digest(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        while chunk := stream.read(CHUNK_BYTES):
            digest.update(chunk)
    return digest.hexdigest()


def canonical(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode("utf-8")).hexdigest()


def verification_receipt(job, cut_sha, plan_sha, artifact):
    """Bind verification to one exact attempt, cut, plan and output artifact."""
    evidence = [binding(job), cut_sha, plan_sha, artifact]
    digest = hashlib.sha256(json.dumps(evidence, sort_keys=True, allow_nan=False).encode()).hexdigest()
    return {"version": CONTRACT, "method": "cooked-plan-check-render", "sha256": digest}


def _text(value, limit=200):
    return type(value) is str and 0 < len(value.strip()) <= limit and bool(TEXT.fullmatch(value))


def _number(value, lower, upper):
    return type(value) in (float, int) and not isinstance(value, bool) and lower <= value <= upper


def detail_from_manifest(manifest, guidance=None):
    """The closed effective traits of a preview, from trusted snapshot/manifest data."""

    def count(key):
        match = re.match(r"\s*(\d+)", str((manifest or {}).get(key, "")))
        return int(match.group(1)) if match else 0

    def state(key):
        return "on" if str((manifest or {}).get(key, "off")).strip().casefold() == "on" else "off"

    cap = {}
    if isinstance(guidance, dict) and isinstance(guidance.get("captions"), dict):
        cap = guidance["captions"]
    return {
        "captions": {
            "present": bool(cap.get("present", True)),
            "size_pct": cap.get("size_pct") if isinstance(cap.get("size_pct"), (int, float))
                        and not isinstance(cap.get("size_pct"), bool) else None,
            "words_per_caption": cap.get("words_per_caption") if type(cap.get("words_per_caption")) is int else None,
        },
        "visuals": {"zooms": count("zooms"), "cards": count("cards")},
        "music": state("music"),
        "sound": state("sfx"),
    }


def revision_detail(plan):
    """The same closed traits computed from a freshly built engine plan (no engine calls)."""
    cap = ((plan or {}).get("captions") or {}).get("style") or {}
    return {
        "captions": {
            "present": bool(cap.get("present", True)),
            "size_pct": cap.get("size_pct") if isinstance(cap.get("size_pct"), (int, float))
                        and not isinstance(cap.get("size_pct"), bool) else None,
            "words_per_caption": cap.get("words_per_caption") if type(cap.get("words_per_caption")) is int else None,
        },
        "visuals": {"zooms": len((plan or {}).get("zooms") or []), "cards": len((plan or {}).get("cards") or [])},
        "music": "on" if (plan or {}).get("music") else "off",
        "sound": "on" if (plan or {}).get("sfx") else "off",
    }


def guidance_with_operation(guidance, action):
    """Apply a caption action to a closed guidance dict; return a new dict (never mutate input)."""
    cap = copy.deepcopy(guidance or {})
    current = cap.get("captions") if isinstance(cap.get("captions"), dict) else {}
    if action == "caption_size_up":
        size = current.get("size_pct")
        new_size = (min(100, max(1, round(size * 1.5)))
                    if isinstance(size, (int, float)) and not isinstance(size, bool) else 8.0)
        if new_size == size:
            new_size = min(100, size + 1)
        cap["captions"] = {**current, "size_pct": new_size}
    elif action == "captions_hide":
        cap["captions"] = {"present": False}
    elif action == "caption_words_down":
        words = current.get("words_per_caption")
        new_words = max(1, words - 1) if type(words) is int else 2
        cap["captions"] = {**current, "words_per_caption": new_words}
    else:
        raise EditError("provider_decision_invalid")
    return cap


def resolve_action(decision, detail, guidance):
    """Map one validated AI action to a bounded operation over the parent's effective state.

    This is the trusted half of interpretation: the decision came from an untrusted model, but the
    target, the bounds and the no-change check are decided here, never by the model.
    """
    action = decision.action
    if type(action) is not str or action not in ACTIONS:
        raise EditError("provider_decision_invalid")
    target = ACTION_TARGET[action]
    expected = copy.deepcopy(detail)
    new_guidance = None
    if target == "captions":
        if not detail["captions"]["present"]:
            # Hidden captions stay hidden: never merge a caption change into closed guidance, which
            # would fail style validation after a job was queued.
            raise EditError("unsupported_revision", detail="Captions are hidden on this preview.")
        new_guidance = guidance_with_operation(guidance, action)
        cap = new_guidance["captions"]
        if action == "captions_hide":
            expected["captions"] = {"present": False, "size_pct": None, "words_per_caption": None}
        elif action == "caption_size_up":
            expected["captions"]["size_pct"] = cap["size_pct"]
        else:
            expected["captions"]["words_per_caption"] = cap["words_per_caption"]
    elif target == "visuals":
        current = detail["visuals"]
        if action == "zoom_off":
            if current["zooms"] <= 0:
                raise EditError("no_change")
            expected["visuals"]["zooms"] = 0
        elif action == "cards_fewer":
            if current["cards"] <= 0:
                raise EditError("no_change")
            expected["visuals"]["cards"] = current["cards"] - 1
        else:
            if current["cards"] <= 0:
                raise EditError("no_change")
            expected["visuals"]["cards"] = current["cards"] + 1
    elif target == "music":
        expected["music"] = "on" if action == "music_on" else "off"
    else:
        expected["sound"] = "on" if action == "sfx_on" else "off"
    if expected == detail:
        raise EditError("no_change")
    return {"target": target, "action": action, "detail": expected, "guidance": new_guidance}


def guidance_for_operations(guidance, operations):
    """Replay caption operations in fixed order so a child job carries cumulative guidance."""
    out = copy.deepcopy(guidance or {})
    for operation in operations or []:
        if operation.get("target") == "captions":
            out = guidance_with_operation(out, operation["action"])
    return out


def guidance_dict(value):
    """Canonical, content-addressed style guidance from a DraftGuidance or an equivalent mapping."""
    if is_dataclass(value) and not isinstance(value, type):
        value = asdict(value)
    if type(value) is not dict or set(value) - {"captions", "pacing"}:
        raise EditError("style_unavailable")
    captions, pacing = value.get("captions"), value.get("pacing")
    out = {}
    if captions is not None:
        if is_dataclass(captions) and not isinstance(captions, type):
            captions = asdict(captions)
        if type(captions) is not dict or set(captions) - {
                "present", "y_pct", "size_pct", "words_per_caption", "lines", "case"}:
            raise EditError("style_unavailable")
        if type(captions.get("present")) is not bool:
            raise EditError("style_unavailable")
        allowed = {"present", "y_pct", "size_pct", "words_per_caption", "lines", "case"}
        clean = {key: item for key, item in captions.items() if key in allowed and item is not None}
        if clean.get("present"):
            if (not _number(clean.get("y_pct"), 0, 100) or not _number(clean.get("size_pct"), 0, 100)
                    or clean["size_pct"] == 0 or type(clean.get("words_per_caption")) is not int
                    or clean["words_per_caption"] < 1 or type(clean.get("lines")) is not int
                    or clean["lines"] < 1 or clean.get("case") not in ("upper", "lower", "sentence")):
                raise EditError("style_unavailable")
        elif len(clean) != 1:
            raise EditError("style_unavailable")
        out["captions"] = clean
    if pacing is not None:
        if is_dataclass(pacing) and not isinstance(pacing, type):
            pacing = asdict(pacing)
        if (type(pacing) is not dict or set(pacing) != {"cuts_per_min"}
                or not _number(pacing["cuts_per_min"], 0, 10 ** 9)):
            raise EditError("style_unavailable")
        out["pacing"] = pacing
    return out


@dataclass(frozen=True)
class StyleSnapshot:
    """The exact saved-style identity and guidance snapshotted into an immutable job."""

    style_id: str
    version: str
    guidance: dict
    instructions: str | None
    guidance_digest: str
    instructions_digest: str

    def row(self):
        return {"style_id": self.style_id, "version": self.version, "guidance": self.guidance,
                "instructions": self.instructions, "guidance_digest": self.guidance_digest,
                "instructions_digest": self.instructions_digest}


def snapshot_style(pin, guidance, *, version=None):
    """Build a content-addressed snapshot for an already-authorized exact pin."""
    style_id, exact = pin.style_id, pin.version if version is None else version
    instructions = pin.instructions
    if instructions is not None and (type(instructions) is not str or len(instructions) > 4000):
        raise EditError("style_unavailable")
    clean = guidance_dict(guidance)
    payload = {"style_id": style_id, "version": exact, "guidance": clean}
    return StyleSnapshot(style_id, exact, clean, instructions,
                         canonical(payload), canonical(instructions or ""))


class StyleCatalog:
    """Saved-style resolver with an optional durable catalog port.

    Hosted composition always supplies durable storage. `_entries` remains a development fixture
    inventory; resolving hosted pins never depends on that process-local inventory.
    """

    def __init__(self, store=None):
        self._entries = {}
        self.store = store

    def add(self, account, program, style_id, version, guidance, *, approved=True, name=None):
        snapshot = snapshot_style(_Pin(style_id, version, None), guidance, version=version)
        if self.store is not None:
            self.store.register(account, program, snapshot, name=name, approved=approved)
        self._entries[(account, program, style_id, version)] = (snapshot, bool(approved))
        return snapshot

    def resolve(self, scope, pin):
        if self.store is not None:
            return self.store.resolve(scope, pin)
        account, program, _ = scope
        key = (account, program, pin.style_id, pin.version)
        for (other_account, other_program, other_id, other_version) in (() if key in self._entries else self._entries):
            if (other_id, other_version) == (pin.style_id, pin.version) and (
                    other_account, other_program) != (account, program):
                raise EditError("style_foreign")
        entry = self._entries.get(key)
        if entry is None:
            if any(k[2] == pin.style_id and k[3] != pin.version for k in self._entries):
                raise EditError("style_stale_version")
            raise EditError("style_not_selected")
        snapshot, approved = entry
        if not approved:
            raise EditError("style_not_approved")
        if snapshot.instructions != pin.instructions:
            # The pin's instructions are video-local and travel with the project; the catalog never
            # stores them. They are snapshotted from the pin itself, not copied from the style.
            snapshot = StyleSnapshot(snapshot.style_id, snapshot.version, snapshot.guidance,
                                     pin.instructions, snapshot.guidance_digest,
                                     canonical(pin.instructions or ""))
        return snapshot


@dataclass(frozen=True)
class _Pin:
    style_id: str
    version: str
    instructions: str | None = None


def validate_manifest(job, data):
    """Validate every field of a worker result. Never trust a worker's view of identity."""
    revision = job.get("parent") is not None
    expected = MANIFEST_FIELDS | REVISION_MANIFEST_FIELDS if revision else MANIFEST_FIELDS
    if type(data) is not dict or set(data) != expected:
        raise EditError("processing_failed")
    if data["binding"] != binding(job) or data["cut_revision"] != job["cut_revision"]:
        raise EditError("processing_failed")
    if (data["style_id"] != _style_field(job, "style_id")
            or data["style_version"] != _style_field(job, "version")
            or data["guidance_digest"] != job["guidance_digest"]
            or data["instructions_digest"] != job["instructions_digest"]):
        raise EditError("processing_failed")
    style_pin = json.loads(job["style_pin"])
    if not _text(data["style_id"]) or not _text(data["style_version"]):
        raise EditError("processing_failed")
    cut = data["artifact"]
    if (type(cut) is not dict or set(cut) != {"bytes", "sha256"}
            or type(cut["bytes"]) is not int or not 0 < cut["bytes"] <= MAX_BYTES
            or not bool(DIGEST.fullmatch(cut["sha256"]))
            or not bool(DIGEST.fullmatch(data["cut_sha256"]))
            or not bool(DIGEST.fullmatch(data["plan_sha256"]))
            or type(data["cut_bytes"]) is not int or not 0 < data["cut_bytes"] <= MAX_BYTES
            or not _number(data["video_s"], 0.001, 1800.1)
            or not _text(data["aspect"], 16) or data["aspect"] != "9:16"):
        raise EditError("processing_failed")
    provenance = data["provenance"]
    expected_provenance = PROVENANCE | REVISION_PROVENANCE if revision else PROVENANCE
    if (type(provenance) is not dict or set(provenance) != expected_provenance
            or any(not _text(provenance[key], 2000 if key == "runtime" else 200)
                   for key in expected_provenance)
            or any(not DIGEST.fullmatch(provenance[key]) for key in DIGEST_FIELDS & set(provenance))
            or provenance["cut_revision"] != job["cut_revision"]
            or provenance["cut_sha256"] != data["cut_sha256"]
            or provenance["style_id"] != data["style_id"]
            or provenance["style_version"] != data["style_version"]
            or provenance["guidance_digest"] != data["guidance_digest"]
            or provenance["instructions_digest"] != data["instructions_digest"]
            or provenance["plan_sha256"] != data["plan_sha256"]
            or provenance["aspect"] != "9:16"):
        raise EditError("processing_failed")
    for key in ("captions", "cards", "zooms", "sfx", "music"):
        if data[key] != provenance[key] or not _text(data[key], 2000):
            raise EditError("processing_failed")
    if data["verification"] != verification_receipt(
            job, data["cut_sha256"], data["plan_sha256"], data["artifact"]):
        raise EditError("processing_failed")
    if not style_pin or type(data["captions"]) is not str:
        raise EditError("processing_failed")
    if revision:
        if (provenance["interpreter_model"] != job["model"]
                or provenance["prompt_sha256"] != job["prompt_sha256"]
                or provenance["decision_digest"] != job["decision_digest"]
                or provenance["parent"] != job["parent"]):
            raise EditError("processing_failed")
        if (data["parent"] != job["parent"] or data["target"] != job["target"]
                or data["request_digest"] != job["request_digest"]
                or data["decision_digest"] != job["decision_digest"] or data["model"] != job["model"]
                or data["prompt_sha256"] != job["prompt_sha256"]
                or data["operation"] != job["operation"]
                or data["applied_operations"] != job["applied_operations"]):
            raise EditError("processing_failed")
        if (not ID.fullmatch(data["parent"] or "") or data["target"] not in TARGETS
                or not DIGEST.fullmatch(data["decision_digest"] or "")
                or not DIGEST.fullmatch(data["prompt_sha256"] or "")
                or not DIGEST.fullmatch(data["request_digest"] or "")
                or not _text(data["model"], 120)):
            raise EditError("processing_failed")
        operation = json.loads(job["operation"])
        detail = data["detail"]
        if (type(detail) is not dict or set(detail) != DETAIL_FIELDS
                or detail != operation["detail"]):
            raise EditError("processing_failed")
        try:
            applied = json.loads(data["applied_operations"])
        except (TypeError, ValueError):
            raise EditError("processing_failed") from None
        if (type(applied) is not list or not applied
                or any(type(item) is not dict or set(item) != {"target", "action", "detail", "guidance"}
                       for item in applied)
                or applied[-1] != operation):
            raise EditError("processing_failed")
        # Published counters must agree with the closed detail the operation promised.
        cap = detail["captions"]
        cards = detail["visuals"]["cards"]
        zooms = detail["visuals"]["zooms"]
        if (type(cards) is not int or type(zooms) is not int or cards < 0 or zooms < 0
                or data["cards"] != f"{cards} cards" or data["zooms"] != f"{zooms} zooms"
                or data["music"] != detail["music"] or data["sfx"] != detail["sound"]
                or (not cap["present"] and data["captions"] != "0 captions")
                or (cap["present"] and data["captions"] == "0 captions")):
            raise EditError("processing_failed")
    return True


def _style_field(job, name):
    pin = json.loads(job["style_pin"])
    return pin.get(name)


class Edits:
    """Application service for a trusted Principal. `styles` and `cut_media` are host-bound ports."""

    def __init__(self, projects, admission, state_dir, *, store, playback_secret, styles, cut_media,
                 interpreter=None):
        self.projects = projects
        self.admission = admission
        self.store = store
        self._state_dir = Path(state_dir)
        self._playback_secret = playback_secret
        self._styles = styles
        self._cut_media = cut_media
        self._interpreter = interpreter  # opt-in port; None means no egress and a named refusal
        self.videos = edit_objects(self._state_dir)

    def workspace(self):
        return tempfile.TemporaryDirectory(prefix="edit-attempt-", dir=self._state_dir)

    def _scope(self, principal, project_id):
        project = self.projects.open(principal, project_id)
        return project.account, project.program, project.id

    def request(self, principal, project_id, revision):
        scope = self._scope(principal, project_id)
        if not self.admission.evaluate(principal).allowed:
            raise EditError("edit_not_allowed")
        if not isinstance(revision, str) or not ID.fullmatch(revision):
            raise EditError("stale_revision")
        return self.store.request(scope, revision, self._styles.resolve, self._cut_media)

    def revise(self, principal, project_id, revision, text, consent=False):
        """Interpret one consented casual request, then queue it against the visible preview.

        The model sees only the request text and minimal preview facts. Its decision is untrusted:
        it is validated into a closed action, mapped to a target and bounded here before any job is
        queued. Clarifications, declines and no-change requests are recorded as turns and refused
        by name; the current preview is never replaced until a validated manifest commits.
        """
        scope = self._scope(principal, project_id)
        if not self.admission.evaluate(principal).allowed:
            raise EditError("edit_not_allowed")
        if not isinstance(revision, str) or not ID.fullmatch(revision):
            raise EditError("stale_revision")
        if not _text(text, 200):
            raise EditError("needs_clarification", detail="Write a short request.",
                            guidance=REVISION_GUIDANCE_BY_CODE["needs_clarification"])
        if consent is not True:
            raise EditError("revision_egress_not_consented")
        if self._interpreter is None:
            raise EditError("interpretation_unavailable")
        context = self.store.revise_context(scope, revision)
        raw, model = self._interpreter.decide(text, context["facts"], 60)
        from .edit_interpretation import interpreted_action
        decision = interpreted_action(raw)
        if decision.kind == "clarify":
            self.store.record_turn(scope, revision, text, "clarification", decision.message,
                                   model, decision.digest)
            raise EditError("needs_clarification", detail=decision.message,
                            guidance=REVISION_GUIDANCE_BY_CODE["needs_clarification"])
        if decision.kind == "decline":
            self.store.record_turn(scope, revision, text, "decline", decision.message,
                                   model, decision.digest)
            raise EditError("unsupported_revision", detail=decision.message,
                            guidance=REVISION_GUIDANCE_BY_CODE["unsupported_revision"])
        try:
            operation = resolve_action(decision, context["detail"], context["guidance"])
        except EditError as error:
            if error.code == "no_change":
                self.store.record_turn(scope, revision, text, "no_change", MESSAGES["no_change"],
                                       model, decision.digest)
            raise
        return self.store.revise(scope, revision, text, decision, operation, model,
                                 self._interpreter.prompt_sha256)

    def status(self, principal, project_id):
        scope = self._scope(principal, project_id)
        (manifest, job, stage, can_start, can_revise, current_cut, current_style_pin,
         turns, approval, blocker, cut_busy) = self.store.status(scope)
        stale_reason = None
        if manifest is not None:
            manifest_style_pin = manifest.get("binding", {}).get("style_pin")
            if (current_style_pin is None or manifest_style_pin != current_style_pin
                    or blocker == "style_stale_version"):
                stale_reason = "style"
            elif manifest["cut_revision"] != current_cut or blocker == "stale_revision":
                stale_reason = "cut"
        return {
            "stage": stage,
            "can_start": can_start,
            "can_revise": can_revise,
            "can_approve": manifest is not None and blocker is None and approval is None,
            "approval_usable": approval is not None and blocker is None,
            "approval_blocker": blocker,
            "approval_message": MESSAGES.get(blocker),
            "stale_reason": stale_reason,
            "cut_in_progress": cut_busy,
            "revision_guidance": REVISION_GUIDANCE,
            "interpreter": {"available": self._interpreter is not None,
                            "name": self._interpreter.name if self._interpreter is not None else None},
            "conversation": turns,
            "state": job["state"] if job else "idle",
            "error": MESSAGES.get(job["error"]) if job and job["state"] == "failed" and job["error"] in MESSAGES else None,
            "review": None if manifest is None else {
                "id": manifest["id"],
                "cut_revision": manifest["cut_revision"],
                "style_id": manifest["style_id"],
                "style_version": manifest["style_version"],
                "video_s": manifest["video_s"],
                "provenance": manifest["provenance"],
                "captions": manifest["captions"],
                "cards": manifest["cards"],
                "zooms": manifest["zooms"],
                "sfx": manifest["sfx"],
                "music": manifest["music"],
                "aspect": manifest["aspect"],
                "parent": manifest.get("parent"),
                "target": manifest.get("target"),
                "detail": manifest.get("detail"),
                "model": manifest.get("model"),
                "decision_digest": manifest.get("decision_digest"),
                "prompt_sha256": manifest.get("prompt_sha256"),
                "playback": self._playback_grant(scope, manifest["id"]),
                "stale": stale_reason is not None,
                "stale_reason": stale_reason,
                "approval": approval,
            },
        }

    @staticmethod
    def _exact_revision(revision):
        if type(revision) is not str or not ID.fullmatch(revision):
            raise EditError("stale_revision")
        return revision

    def approve(self, principal, project_id, revision):
        return self.store.approve(self._scope(principal, project_id), self._exact_revision(revision))

    def _prerequisite(self, principal, project_id, revision, action):
        approval = self.store.prerequisite(self._scope(principal, project_id), self._exact_revision(revision))
        return {"eligible": True, "prerequisite_only": True, "dispatched": False,
                "action": action, "approval": approval,
                "message": "Prerequisites verified. No downstream action was dispatched."}

    def learning_prerequisite(self, principal, project_id, revision):
        return self._prerequisite(principal, project_id, revision, "learning")

    def master_prerequisite(self, principal, project_id, revision):
        return self._prerequisite(principal, project_id, revision, "master")

    def _signature(self, scope, revision, expires):
        payload = json.dumps(["edit-playback-v1", scope, revision, expires]).encode()
        return hmac.new(self._playback_secret, payload, hashlib.sha256).hexdigest()

    def _playback_grant(self, scope, revision):
        expires = int(self.store.clock()) + PLAYBACK_SECONDS
        return f"{expires}.{self._signature(scope, revision, expires)}"

    def playback_manifest(self, principal, project_id, revision, grant):
        scope = self._scope(principal, project_id)
        match = re.fullmatch(r"([0-9]{1,14})\.([a-f0-9]{64})", grant or "")
        if (not match or not hmac.compare_digest(match[2], self._signature(scope, revision, int(match[1])))):
            raise EditError("not_found")
        if int(match[1]) <= self.store.clock():
            raise EditError("playback_expired")
        manifest = self.store.revision(scope, revision)
        if manifest is None:
            raise EditError("not_found")
        return manifest

    def playback(self, principal, project_id, revision, grant):
        manifest = self.playback_manifest(principal, project_id, revision, grant)
        try:
            stream = self.videos.finalized_path(manifest["artifact"]["key"]).open("rb")
        except OSError:
            raise EditError("not_found") from None
        if os.fstat(stream.fileno()).st_size != manifest["artifact"]["bytes"]:
            stream.close()
            raise EditError("not_found")
        return stream, manifest["artifact"]["bytes"]

    def publish(self, job, data, video):
        """Stream a complete, validated artifact into the private edit root, then publish atomically."""
        if not self.store.work_input(job):
            return False
        try:
            validate_manifest(job, data)
            cut_path = self._cut_media((job["account"], job["program"], job["project_id"]),
                                       job["cut_revision"])
            if (data["cut_sha256"] != file_digest(cut_path)
                    or data["cut_bytes"] != cut_path.stat().st_size):
                raise EditError("processing_failed")
        except (TypeError, AttributeError, KeyError, ValueError, OverflowError,
                OSError, EditError):
            raise EditError("processing_failed") from None
        key, revision = secrets.token_hex(32), secrets.token_hex(16)
        digest, size = hashlib.sha256(), 0
        try:
            with self.videos.create(key) as target, Path(video).open("rb") as source:
                while chunk := source.read(CHUNK_BYTES):
                    size += len(chunk)
                    if size > MAX_BYTES:
                        raise EditError("processing_failed")
                    digest.update(chunk)
                    target.write(chunk)
                target.flush()
                os.fsync(target.fileno())
            if size != data["artifact"]["bytes"] or digest.hexdigest() != data["artifact"]["sha256"]:
                raise EditError("processing_failed")
            self.videos.finalize(key)
            fd = os.open(self.videos.finalized_path(key).parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        except Exception:
            self.videos.remove(key)
            raise
        manifest = {**data, "id": revision, "artifact": {**data["artifact"], "key": key}}
        if not self.store.publish(job, manifest):
            self.videos.remove(key)
            return False
        return True

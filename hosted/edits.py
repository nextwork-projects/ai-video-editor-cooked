"""Private styled-preview review: revision-bound edit jobs, manifest validation and playback.

This module is the trusted boundary for Story 4.1. It owns no engine code: the cooked. planner and
renderer stay untouched and are reached only through the hosted worker adapter. Every command and
every media read is scoped from an authenticated Principal through Projects, and every published
preview carries immutable cut/style provenance inside a validated manifest. A preview is never an
approval, never consumes the master allowance, and never writes a saved style.
"""
from __future__ import annotations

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
PLAYBACK_SECONDS = 600

MESSAGES = {
    "not_found": "This edit preview is not available.",
    "edit_not_allowed": "Your account is not currently admitted to start styling.",
    "cut_not_approved": "Approve the current draft before styling.",
    "stale_revision": "This draft has changed. Reload the current draft and approve it before styling again.",
    "cut_in_progress": "Wait for the current cut request to finish before styling.",
    "cut_unavailable": "The approved cut is unavailable. Reload the draft and try again.",
    "edit_in_progress": "Wait for the current styling request to finish.",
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
        self.guidance = guidance or (STYLE_GUIDANCE.get(code) if code in STYLE_RECOVERY else None)


STYLE_GUIDANCE = {
    "style_not_selected": "Open the project and select an approved named style, then approve the cut.",
    "style_not_approved": "Open saved styles, approve the current version of that named style, then select it again.",
    "style_stale_version": "Reload saved styles and select the current approved version of that named style.",
    "style_foreign": "Select a named style saved under your own account and approve its current version.",
    "style_unavailable": "Reload saved styles and select the named style again.",
}


def binding(job):
    """Immutable identity of one attempt. A worker result bound to anything else is refused."""
    return {"version": CONTRACT, "operation": "styled_preview",
            **{key: job[key] for key in JOB_FIELDS}}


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
    """Process-local saved-style resolver for this proof of concept.

    The named-style catalog is process-local here; the dispatch transaction snapshots the exact
    identity and guidance into the job, so the worker never consults this registry and cannot drift
    to a different version. Entries are account/program scoped, so a foreign or unapproved style is
    a named refusal rather than a silent substitution.
    """

    def __init__(self):
        self._entries = {}

    def add(self, account, program, style_id, version, guidance, *, approved=True):
        snapshot = snapshot_style(_Pin(style_id, version, None), guidance, version=version)
        self._entries[(account, program, style_id, version)] = (snapshot, bool(approved))
        return snapshot

    def resolve(self, scope, pin):
        account, program, _ = scope
        key = (account, program, pin.style_id, pin.version)
        for (other_account, other_program, other_id, other_version) in self._entries:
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
    if type(data) is not dict or set(data) != MANIFEST_FIELDS:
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
    if (type(provenance) is not dict or set(provenance) != PROVENANCE
            or any(not _text(provenance[key], 2000 if key == "runtime" else 200) for key in PROVENANCE)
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
    return True


def _style_field(job, name):
    pin = json.loads(job["style_pin"])
    return pin.get(name)


class Edits:
    """Application service for a trusted Principal. `styles` and `cut_media` are host-bound ports."""

    def __init__(self, projects, admission, state_dir, *, store, playback_secret, styles, cut_media):
        self.projects = projects
        self.admission = admission
        self.store = store
        self._state_dir = Path(state_dir)
        self._playback_secret = playback_secret
        self._styles = styles
        self._cut_media = cut_media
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

    def status(self, principal, project_id):
        scope = self._scope(principal, project_id)
        manifest, job, stage, can_start, current_cut = self.store.status(scope)
        busy = bool(job and job["state"] in ("queued", "running"))
        return {
            "stage": stage,
            "can_start": can_start,
            "state": "no_change" if job and job["error"] == "no_change" else job["state"] if job else "idle",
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
                "playback": self._playback_grant(scope, manifest["id"]),
                "stale": manifest["cut_revision"] != current_cut,
                "approval": None,  # Story 4.3 owns approval; a preview is never an approval.
            },
        }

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

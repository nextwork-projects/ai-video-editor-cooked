"""Callable, owner-scoped raw intake. No HTTP adapter, job dispatch or usage mutation.

Intent state is process-local. The private filesystem adapter is real; durable intent and
object reconciliation across restarts remain a deployment gate (see README.md).
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import re
import secrets
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from threading import RLock

from .access import Principal

MAX_BYTES = 2_000_000_000
CHUNK_BYTES = 1024 * 1024
RAW_FOOTAGE = "raw_footage"
# Adapter capability boundary, not the product's selected media policy. Never enable
# playlist, manifest or image-sequence demuxers that can open secondary input files.
SELF_CONTAINED_CONTAINERS = frozenset(("mov", "matroska", "avi", "flv", "mpeg", "mpegts", "ogg"))


@dataclass(frozen=True)
class UploadResult:
    outcome: str
    intent_id: str | None = None
    source: str | None = None
    reason: str | None = None
    guidance: str | None = None
    cleanup_pending: bool = False


class UploadError(Exception):
    def __init__(self, reason, guidance):
        super().__init__(reason)
        self.reason, self.guidance = reason, guidance


@dataclass(frozen=True)
class MediaConfig:
    """Explicit host policy, with FFmpeg demuxer/codec names; no production defaults."""

    containers: tuple[str, ...]
    video_codecs: tuple[str, ...]
    audio_codecs: tuple[str, ...]
    require_audio: bool
    probe_timeout: float
    decode_timeout: float

    def __post_init__(self):
        for name in ("containers", "video_codecs", "audio_codecs"):
            values = getattr(self, name)
            if not isinstance(values, (tuple, list)) or (name != "audio_codecs" and not values):
                raise ValueError(f"explicit {name} configuration is required")
            if any(not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9_]+", value)
                   for value in values):
                raise ValueError(f"invalid {name}")
            object.__setattr__(self, name, tuple(values))
        if not set(self.containers).issubset(SELF_CONTAINED_CONTAINERS):
            raise ValueError("only supported self-contained video containers may be configured")
        if type(self.require_audio) is not bool or (self.require_audio and not self.audio_codecs):
            raise ValueError("explicit audio policy is required")
        for name in ("probe_timeout", "decode_timeout"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
                raise ValueError(f"{name} must be a finite positive timeout")


class FFmpegValidator:
    def __init__(self, config, *, ffprobe="ffprobe", ffmpeg="ffmpeg"):
        if not isinstance(config, MediaConfig):
            raise ValueError("media acceptance and timeout configuration is required")
        self.config = config
        self.ffprobe, self.ffmpeg = ffprobe, ffmpeg

    @staticmethod
    def _run(command, timeout):
        try:
            # show_entries omits tags; progress emits only counters, never media or private paths.
            result = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                    stderr=subprocess.DEVNULL, timeout=timeout, check=False)
        except (OSError, subprocess.TimeoutExpired):
            raise UploadError("validation_unavailable", "Retry when the configured media service is available.")
        if result.returncode:
            raise UploadError("media_rejected", "Upload a complete video supported by this service.")
        return result.stdout

    def validate(self, path):
        config = self.config
        restrictions = ["-protocol_whitelist", "file", "-format_whitelist", ",".join(config.containers)]
        raw = self._run([self.ffprobe, "-v", "error", *restrictions, "-show_entries",
                         "format=format_name:stream=codec_type,codec_name,width,height:stream_disposition=attached_pic",
                         "-of", "json", str(path)], config.probe_timeout)
        try:
            metadata = json.loads(raw)
            streams = metadata["streams"]
            formats = metadata["format"]["format_name"].split(",")
            videos = [stream for stream in streams if stream.get("codec_type") == "video"]
            audio = [stream for stream in streams if stream.get("codec_type") == "audio"]
            accepted = (bool(set(formats).intersection(config.containers))
                        and any(not stream.get("disposition", {}).get("attached_pic", 0) for stream in videos)
                        and all(stream.get("codec_name") in config.video_codecs
                                and stream.get("width", 0) > 0 and stream.get("height", 0) > 0
                                for stream in videos)
                        and all(stream.get("codec_name") in config.audio_codecs for stream in audio)
                        and (bool(audio) or not config.require_audio))
        except (ValueError, KeyError, TypeError, AttributeError):
            accepted = False
        if not accepted:
            raise UploadError("media_rejected", "Upload a video with the configured container, codecs and audio policy.")
        decoded = self._run([self.ffmpeg, "-nostdin", "-hide_banner", "-v", "error", "-xerror",
                             *(["-abort_on", "empty_output_stream"] if config.require_audio else []),
                             "-err_detect", "explode", *restrictions, "-i", str(path),
                             "-map", "0:v", "-map", "0:a?", "-sn", "-dn", "-progress", "pipe:1",
                             "-stats_period", str(max(1, config.decode_timeout)), "-f", "null", "-"],
                            config.decode_timeout)
        if not any(int(frame) > 0 for frame in re.findall(rb"(?m)^frame=\s*(\d+)", decoded)):
            raise UploadError("media_rejected", "Upload a complete video containing decodable frames.")


class PrivateLocalObjects:
    """Host-owned directory, opaque keys, exclusive staging and immutable final files.

    The host must supply an exclusive private root, never a directory served by HTTP.
    Paths are internal validator inputs and never returned by the upload service.
    """

    def __init__(self, root):
        root = Path(root)
        if root.is_symlink():
            raise ValueError("private storage root must not be a symlink")
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        root.chmod(0o700)
        self._root = root.resolve()
        self._lock = RLock()
        self._allocated = set()
        self._finalized = set()

    def _path(self, key, suffix):
        if not isinstance(key, str) or not re.fullmatch(r"[0-9a-f]{64}", key):
            raise ValueError("invalid object key")
        return self._root / (key + suffix)

    def create(self, key):
        with self._lock:
            if os.path.lexists(self._path(key, ".blob")):
                raise FileExistsError("object key already finalized")
            fd = os.open(self._path(key, ".part"), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            self._allocated.add(key)
            try:
                return os.fdopen(fd, "wb")
            except Exception:
                os.close(fd)
                self.remove(key)
                raise

    def staged_path(self, key):
        return self._path(key, ".part")

    def finalized_path(self, key):
        """Resolve an immutable object for a trusted, already authorized consumer."""
        path = self._path(key, ".blob")
        if path.is_symlink() or not path.is_file() or path.stat().st_size <= 0:
            raise FileNotFoundError("private object not available")
        return path

    def finalize(self, key):
        with self._lock:
            staged, final = self._path(key, ".part"), self._path(key, ".blob")
            staged.chmod(0o400)
            # link is exclusive: even a collision cannot replace an existing immutable object.
            os.link(staged, final)
            self._finalized.add(key)
            staged.unlink()

    def remove(self, key):
        with self._lock:
            for suffix in (".part", ".blob"):
                path = self._path(key, suffix)
                if suffix == ".part" and key not in self._allocated:
                    continue
                if suffix == ".blob" and key not in self._finalized:
                    continue  # Never delete a final object this adapter did not publish.
                try:
                    if os.name == "nt":
                        path.chmod(0o600)
                    path.unlink()
                except FileNotFoundError:
                    pass
                if suffix == ".blob":
                    self._finalized.discard(key)
                else:
                    self._allocated.discard(key)


def edit_objects(state_dir):
    """A distinct private root for styled-preview media, never the raw or cut key space."""
    return PrivateLocalObjects(Path(state_dir) / "edit-objects")


@dataclass
class _Intent:
    id: str
    account: str
    program: str
    project_id: str
    key: str
    length: int
    expires_at: datetime
    result: UploadResult
    attachment_uncertain: bool = False
    lock: object = field(default_factory=RLock)

    @property
    def source(self):
        return "raw_" + self.key


class Uploads:
    def __init__(self, store, admission, objects, validator, *, ttl, clock=None):
        if not isinstance(ttl, timedelta) or ttl <= timedelta(0):
            raise ValueError("a positive upload expiry is required")
        if validator is None or not callable(getattr(validator, "validate", None)):
            raise ValueError("a configured media validator is required")
        self._store, self._admission = store, admission
        self._objects, self._validator, self._ttl = objects, validator, ttl
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._lock, self._intents = RLock(), {}

    def _now(self):
        instant = self._clock()
        if instant.utcoffset() is None:
            instant = instant.replace(tzinfo=timezone.utc)
        return instant.astimezone(timezone.utc)

    def _authorize(self, principal):
        if not isinstance(principal, Principal):
            raise UploadError("no_identity_context", "Sign in to upload footage.")
        account = self._admission.accounts.by_id(principal.account)
        if account is None or account.address != principal.address:
            raise UploadError("no_identity_context", "Sign in to upload footage.")
        decision = self._admission.evaluate(principal)
        if not decision.allowed:
            raise UploadError(decision.state, decision.guidance)
        return account.id

    @staticmethod
    def _denied(error, *, cleanup_pending=False):
        return UploadResult("denied", reason=error.reason, guidance=error.guidance,
                            cleanup_pending=cleanup_pending)

    @staticmethod
    def _unavailable():
        return UploadResult("denied", reason="upload_unavailable",
                            guidance="Retry when the upload service is available.")

    def _project(self, account, project_id):
        project = self._store.by_id(account, self._admission.program, project_id)
        if project is None:
            raise UploadError("unknown_project", "This project is not available.")
        return project

    def _intent(self, account, intent_id):
        with self._lock:
            intent = self._intents.get(intent_id) if isinstance(intent_id, str) else None
        if intent is None or (intent.account, intent.program) != (account, self._admission.program):
            raise UploadError("unknown_upload", "This upload is not available. Start a new upload.")
        self._project(account, intent.project_id)
        return intent

    def begin(self, principal, project_id, declared_length, *, file_count=1, purpose=RAW_FOOTAGE):
        try:
            account = self._authorize(principal)
            project = self._project(account, project_id)
            if purpose != RAW_FOOTAGE:
                raise UploadError("invalid_purpose", "Use raw footage intake for one source video only.")
            if type(file_count) is not int or file_count != 1:
                raise UploadError("invalid_file_count", "Choose exactly one raw footage file.")
            if type(declared_length) is not int or not 0 < declared_length <= MAX_BYTES:
                raise UploadError("invalid_length", "Declare the complete file size, at most 2,000,000,000 bytes.")
            if project.source is not None:
                raise UploadError("source_occupied", "This project already has footage. Use a project with an empty source.")
            with self._lock:
                intent_id, key = secrets.token_hex(32), secrets.token_hex(32)
                if intent_id in self._intents or any(item.key == key for item in self._intents.values()):
                    raise UploadError("upload_unavailable", "Retry starting the upload.")
                result = UploadResult("ready", intent_id)
                self._intents[intent_id] = _Intent(intent_id, account, self._admission.program,
                                                  project.id, key, declared_length,
                                                  self._now() + self._ttl, result)
            return result
        except UploadError as error:
            return self._denied(error)
        except Exception:
            return self._unavailable()

    def _cleanup(self, intent):
        """Caller holds intent lock. Read publication authority before ANY object removal.

        An attachment adapter may throw after committing. An uncertain lookup retains bytes
        and a retryable pending state; response delivery never authorizes deletion.
        """
        try:
            project = self._store.by_id(intent.account, intent.program, intent.project_id)
            if project is not None and project.source == intent.source:
                intent.attachment_uncertain = False
                intent.result = UploadResult("completed", intent.id, intent.source)
                return intent.result
            if project is None and intent.attachment_uncertain:
                # Attachment may have committed before deletion retired the record. A missing
                # live record cannot prove this candidate never attached; retain these bytes
                # for the unresolved retention decision, with maintenance still retryable.
                return intent.result
            intent.attachment_uncertain = False
            # The adapter records exclusive allocation before wrapping the descriptor,
            # and removes only objects it owns, including failed create() attempts.
            self._objects.remove(intent.key)
            pending = False
        except Exception:
            pending = True
        previous = intent.result
        intent.result = UploadResult("rejected", intent.id, reason=previous.reason,
                                     guidance=previous.guidance, cleanup_pending=pending)
        return intent.result

    def _reject(self, intent, reason, guidance):
        if intent.result.outcome == "completed":
            return intent.result
        intent.result = UploadResult("rejected", intent.id, reason=reason, guidance=guidance,
                                     cleanup_pending=True)
        return self._cleanup(intent)

    def receive(self, principal, intent_id, stream):
        try:
            account = self._authorize(principal)
            intent = self._intent(account, intent_id)
        except UploadError as error:
            return self._denied(error)
        except Exception:
            return self._unavailable()
        with intent.lock:
            try:
                # Recheck after waiting for a concurrent call on this intent.
                self._authorize(principal)
                self._project(account, intent.project_id)
                if intent.result.outcome != "ready":
                    return intent.result
                if self._now() >= intent.expires_at:
                    raise UploadError("upload_expired", "Start a new upload and send the complete file.")
                if self._project(account, intent.project_id).source is not None:
                    raise UploadError("source_occupied", "This project already has footage.")
                total = 0
                target = self._objects.create(intent.key)
                with target:
                    while True:
                        requested = min(CHUNK_BYTES, MAX_BYTES - total + 1, intent.length - total + 1)
                        chunk = stream.read(requested)
                        if self._now() >= intent.expires_at:
                            raise UploadError("upload_expired", "Start a new upload and send the complete file.")
                        if not isinstance(chunk, bytes) or len(chunk) > requested:
                            raise UploadError("invalid_stream", "Retry with one bounded binary file stream.")
                        if not chunk:
                            break
                        total += len(chunk)
                        if total > MAX_BYTES:
                            raise UploadError("file_too_large", "Choose footage at most 2,000,000,000 bytes.")
                        if total > intent.length:
                            raise UploadError("length_mismatch", "Retry with the complete file and its exact size.")
                        if target.write(chunk) != len(chunk):
                            raise OSError("incomplete storage write")
                    if total != intent.length:
                        raise UploadError("length_mismatch", "Retry with the complete file and its exact size.")
                    target.flush()
                    os.fsync(target.fileno())
                if self._now() >= intent.expires_at:
                    raise UploadError("upload_expired", "Start a new upload and send the complete file.")
                self._validator.validate(self._objects.staged_path(intent.key))
                if self._now() >= intent.expires_at:
                    raise UploadError("upload_expired", "Start a new upload and send the complete file.")
                self._objects.finalize(intent.key)
                self._authorize(principal)
                if self._now() >= intent.expires_at:
                    raise UploadError("upload_expired", "Start a new upload and send the complete file.")
                # Prepare the outcome before the single project-store publication.
                completed = UploadResult("completed", intent.id, intent.source)
                intent.attachment_uncertain = True
                attached = self._store.attach_source_if_empty(account, intent.program,
                                                                intent.project_id, intent.source)
                intent.attachment_uncertain = False
                if attached is None:
                    raise UploadError("source_occupied", "This project is unavailable or already has footage.")
                intent.result = completed
                # Retain the committed source even if deletion or admission loss won before
                # the adapter delivered its successful reply; that reply grants no access.
                self._authorize(principal)
                self._project(account, intent.project_id)
                return completed
            except UploadError as error:
                result = self._reject(intent, error.reason, error.guidance)
                # Admission/ownership loss never discloses a possibly completed source.
                try:
                    self._authorize(principal)
                    self._project(account, intent.project_id)
                except UploadError as denied:
                    return self._denied(denied, cleanup_pending=result.cleanup_pending)
                except Exception:
                    return self._unavailable()
                return result
            except Exception:
                result = self._reject(intent, "upload_failed", "Retry with a new upload when the service is available.")
                try:
                    self._authorize(principal)
                    self._project(account, intent.project_id)
                except UploadError as denied:
                    return self._denied(denied, cleanup_pending=result.cleanup_pending)
                except Exception:
                    return self._unavailable()
                return result

    def status(self, principal, intent_id):
        try:
            account = self._authorize(principal)
            intent = self._intent(account, intent_id)
        except UploadError as error:
            return self._denied(error)
        except Exception:
            return self._unavailable()
        with intent.lock:
            try:
                self._authorize(principal)
                self._project(account, intent.project_id)
                if intent.result.outcome == "ready" and self._now() >= intent.expires_at:
                    return self._reject(intent, "upload_expired", "Start a new upload and send the complete file.")
            except UploadError as error:
                return self._denied(error)
            except Exception:
                return self._unavailable()
            return intent.result

    def cleanup(self, principal, intent_id):
        """Explicit cancellation/cleanup retry, including partially removed objects."""
        try:
            account = self._authorize(principal)
            intent = self._intent(account, intent_id)
        except UploadError as error:
            return self._denied(error)
        except Exception:
            return self._unavailable()
        with intent.lock:
            try:
                self._authorize(principal)
                self._project(account, intent.project_id)
            except UploadError as error:
                return self._denied(error)
            except Exception:
                return self._unavailable()
            if intent.result.outcome == "completed":
                return intent.result
            if intent.result.outcome == "ready":
                return self._reject(intent, "upload_cancelled", "Start a new upload when ready.")
            return self._cleanup(intent)

    def pending_cleanup(self):
        """Host-maintenance inventory, not a request/session API."""
        with self._lock:
            return tuple(intent.id for intent in self._intents.values() if intent.result.cleanup_pending)

    def reconcile(self):
        """Host-maintenance retry of pending cleanup and expired abandoned intents.

        Does not require a still-admitted creator; skips an in-flight receive instead of
        racing its attachment. Durable/restart reconciliation is not provided here.
        """
        with self._lock:
            intents = tuple(self._intents.values())
        results = []
        for intent in intents:
            if not intent.lock.acquire(blocking=False):
                continue
            try:
                if intent.result.cleanup_pending:
                    results.append(self._cleanup(intent))
                elif intent.result.outcome == "ready" and self._now() >= intent.expires_at:
                    results.append(self._reject(intent, "upload_expired", "Start a new upload and send the complete file."))
            except Exception:
                # Leave this intent retryable; a failing clock must not stop unrelated cleanup.
                results.append(self._unavailable())
            finally:
                intent.lock.release()
        return tuple(results)

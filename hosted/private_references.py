"""Private reference media for hosted style drafts.

Local filesystem adapter behind ``style_drafts.PrivateReferences``: one immutable object per
validated reference, scoped to environment, program and account. Bytes are validated by the
configured media validator before publication. This is a development/staging foundation: retention,
physical erasure and deployed private object storage remain open release gates.
"""
from __future__ import annotations

import os
import re
import secrets
from contextlib import contextmanager
from pathlib import Path

from .style_drafts import DraftScope, ReferenceObject, STYLE_REFERENCE

REFERENCE_ID = re.compile(r"ref_[0-9a-f]{32}")
_SCOPE_PART = re.compile(r"[A-Za-z0-9_.:-]{1,64}")
CHUNK_BYTES = 1024 * 1024
MAX_REFERENCE_BYTES = 200_000_000


class ReferenceError(Exception):
    def __init__(self, reason, guidance):
        super().__init__(reason)
        self.reason, self.guidance = reason, guidance


class PrivateReferenceStore:
    """Owner-only reference objects under one state directory."""

    def __init__(self, root, validator, *, max_bytes=MAX_REFERENCE_BYTES):
        if validator is None or not callable(getattr(validator, "validate", None)):
            raise ValueError("a configured media validator is required")
        if type(max_bytes) is not int or max_bytes <= 0:
            raise ValueError("a positive reference byte limit is required")
        self.root = Path(root)
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        self._validator, self._max_bytes = validator, max_bytes

    @staticmethod
    def _checked_scope(scope):
        if (type(scope) is not DraftScope
                or any(type(part) is not str or not _SCOPE_PART.fullmatch(part)
                       for part in (scope.environment, scope.program, scope.account))):
            raise ReferenceError("invalid_scope", "Sign in again to analyze references.")
        return scope

    def _directory(self, scope):
        return self.root / scope.environment / scope.program / scope.account

    def _path(self, scope, reference_id):
        return self._directory(scope) / f"{reference_id}.blob"

    def intake(self, scope, stream, declared_length):
        """Read exactly the declared bytes, validate them, then publish one immutable object."""
        self._checked_scope(scope)
        if type(declared_length) is not int or not 0 < declared_length <= self._max_bytes:
            raise ReferenceError("invalid_length", "Choose a non-empty reference video within the size limit.")
        directory = self._directory(scope)
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        reference_id = "ref_" + secrets.token_hex(16)
        part, final = directory / f"{reference_id}.part", self._path(scope, reference_id)
        total = 0
        try:
            with os.fdopen(os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as target:
                while True:
                    requested = min(CHUNK_BYTES, self._max_bytes - total + 1, declared_length - total + 1)
                    chunk = stream.read(requested)
                    if type(chunk) is not bytes or len(chunk) > requested:
                        raise ReferenceError("invalid_stream", "Retry with one bounded binary file stream.")
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > self._max_bytes:
                        raise ReferenceError("file_too_large", "Choose a smaller reference video.")
                    if total > declared_length:
                        raise ReferenceError("length_mismatch", "Retry with the complete file and its exact size.")
                    if target.write(chunk) != len(chunk):
                        raise ReferenceError("upload_failed", "Retry when the reference service is available.")
                if total != declared_length:
                    raise ReferenceError("length_mismatch", "Retry with the complete file and its exact size.")
                target.flush()
                os.fsync(target.fileno())
            try:
                self._validator.validate(part)
            except Exception:
                raise ReferenceError("media_rejected",
                                     "Choose a supported, complete video with an audio track.") from None
            os.chmod(part, 0o400)
            os.replace(part, final)
            return reference_id
        except ReferenceError:
            part.unlink(missing_ok=True)
            raise
        except OSError:
            part.unlink(missing_ok=True)
            raise ReferenceError("upload_failed", "Retry when the reference service is available.") from None

    def resolve(self, scope, reference_id):
        try:
            self._checked_scope(scope)
        except ReferenceError:
            return None
        if type(reference_id) is not str or not REFERENCE_ID.fullmatch(reference_id):
            return None
        if not self._path(scope, reference_id).is_file():
            return None
        return ReferenceObject(reference_id, scope, STYLE_REFERENCE, True)

    @contextmanager
    def open_media(self, reference):
        if (type(reference) is not ReferenceObject or reference.purpose != STYLE_REFERENCE
                or reference.validated is not True
                or self.resolve(reference.scope, reference.id) != reference):
            raise ReferenceError("reference_unavailable", "Choose references again.")
        with self._path(reference.scope, reference.id).open("rb") as stream:
            yield stream

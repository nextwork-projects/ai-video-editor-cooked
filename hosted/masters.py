"""Local final master queue. Only successful publication consumes allowance."""
from __future__ import annotations

import json
import os
import secrets
from pathlib import Path
from time import time

from .edits import EditError, ID, file_digest

QUEUE_SECONDS = 3600
LEASE_SECONDS = 1800
MAX_ATTEMPTS = 2
MESSAGES = {
    "not_found": "This master is not available.",
    "master_busy": "A master is already queued or rendering for your account.",
    "master_allowance_exhausted": "No master render allowance remains.",
    "master_policy_unavailable": "The master render allowance could not be confirmed.",
    "master_failed": "The master could not be prepared. You can retry.",
    "master_expired": "The master did not finish in time. You can retry.",
    "export_unavailable": "The timeline export is unavailable for this master.",
    "master_stale": "The approved edit changed before the master was ready.",
    "edit_not_allowed": "Your account is not currently admitted to start styling.",
}


class MasterError(Exception):
    def __init__(self, code):
        self.code = code
        self.message = MESSAGES[code]
        super().__init__(self.message)


class Masters:
    def __init__(self, edits, entitlements, *, clock=time):
        self.edits, self.entitlements, self.clock = edits, entitlements, clock
        self.db = edits.store.db

    def _scope(self, principal, project_id):
        return self.edits._scope(principal, project_id)

    @staticmethod
    def _job_scope(job):
        return job["account"], job["program"], job["project_id"]

    def _allowance(self, scope):
        from .entitlements import EntitlementError
        try:
            return self.entitlements.decide(scope[0], "master.render", program=scope[1])
        except EntitlementError:
            raise MasterError("master_policy_unavailable") from None

    def _expire(self, db):
        now = self.clock()
        db.execute(
            "UPDATE master_renders SET state = CASE WHEN attempt < ? THEN 'queued' ELSE 'failed' END, "
            "lease=NULL, expires=NULL, error='master_expired', deadline=? WHERE state='running' AND expires<=?",
            (MAX_ATTEMPTS, now + QUEUE_SECONDS, now))
        db.execute("UPDATE master_renders SET state='failed', error='master_expired' "
                   "WHERE state='queued' AND deadline<=?", (now,))

    @staticmethod
    def _active(db, account):
        return db.execute("SELECT id FROM master_renders WHERE account=? AND state IN ('queued','running')",
                          (account,)).fetchone()

    def _manifest(self, db, scope, revision):
        if self.edits.store._live(db, *scope) is None:
            raise MasterError("not_found")
        manifest = self.edits.store._manifest(db, scope[2], revision)
        if manifest is None:
            raise MasterError("not_found")
        return manifest

    def _source_job(self, db, scope, manifest):
        row = db.execute("SELECT * FROM edit_jobs WHERE id=? AND account=? AND program=? AND project_id=? "
                         "AND state='completed'", (manifest["binding"]["id"], *scope)).fetchone()
        if row is None:
            raise MasterError("master_failed")
        return dict(row)

    def _archive(self, source_job):
        raw = source_job.get("stills_artifact")
        info = json.loads(raw).get("archive") if raw else None
        if info:
            path = self.edits.videos.finalized_path(info["key"])
            if path.is_file():
                return path, info
        return None

    @staticmethod
    def _view(row):
        return {key: row[key] for key in ("id", "revision", "state", "error", "mode")}

    def status(self, principal, project_id):
        scope = self._scope(principal, project_id)
        with self.db.transaction() as db:
            self._expire(db)
            project = self.edits.store._live(db, *scope)
            if project is None:
                raise MasterError("not_found")
            rows = db.execute("SELECT * FROM master_renders WHERE project_id=? ORDER BY rowid DESC LIMIT 100",
                              (project_id,)).fetchall()
            revision = project["edit_revision"]
            mode = None
            try:
                self.edits.store.require_edit_approval(db, scope, revision)
                manifest = self._manifest(db, scope, revision)
                mode = "plan" if self._archive(self._source_job(db, scope, manifest)) else "approved_video"
                allowance = self._allowance(scope)
            except (MasterError, EditError) as error:
                blocker = error.code
                remaining = None
            else:
                remaining = allowance.remaining
                blocker = ("master_allowance_exhausted" if not allowance.allowed else
                           "master_busy" if self._active(db, scope[0]) else None)
                if not self.edits.admission.evaluate(principal).allowed:
                    blocker = "edit_not_allowed"
            return {"revision": revision, "mode": mode, "remaining": remaining, "blocker": blocker,
                    "message": MESSAGES.get(blocker), "renders": [self._view(row) for row in rows],
                    "can_render": blocker is None and not any(
                        row["revision"] == revision and row["state"] == "ready" for row in rows)}

    def request(self, principal, project_id, revision):
        scope = self._scope(principal, project_id)
        if not isinstance(revision, str) or not ID.fullmatch(revision):
            raise EditError("stale_revision")
        with self.db.transaction() as db:
            self._expire(db)
            existing = db.execute("SELECT * FROM master_renders WHERE project_id=? AND revision=?",
                                  (project_id, revision)).fetchone()
            if existing is not None and existing["state"] != "failed":
                return {**self._view(existing), "replayed": True}
            if not self.edits.admission.evaluate(principal).allowed:
                raise MasterError("edit_not_allowed")
            approval = self.edits.store.require_edit_approval(db, scope, revision)
            if self._active(db, scope[0]):
                raise MasterError("master_busy")
            if not self._allowance(scope).allowed:
                raise MasterError("master_allowance_exhausted")
            manifest = self._manifest(db, scope, revision)
            mode = "plan" if self._archive(self._source_job(db, scope, manifest)) else "approved_video"
            job_id = existing["id"] if existing else secrets.token_hex(16)
            db.execute(
                "INSERT INTO master_renders(id,account,program,project_id,revision,approval_id,state,mode,deadline) "
                "VALUES (?,?,?,?,?,?,'queued',?,?) ON CONFLICT(project_id,revision) DO UPDATE SET "
                "state='queued',mode=excluded.mode,attempt=0,error=NULL,deadline=excluded.deadline",
                (job_id, *scope, revision, approval["id"], mode, self.clock() + QUEUE_SECONDS))
            return {"id": job_id, "revision": revision, "state": "queued", "mode": mode, "replayed": False}

    def claim(self):
        with self.db.transaction() as db:
            self._expire(db)
            row = db.execute("SELECT * FROM master_renders WHERE state='queued' ORDER BY rowid LIMIT 1").fetchone()
            if row is None:
                return None
            job = {**dict(row), "state": "running", "lease": secrets.token_hex(16),
                   "expires": self.clock() + LEASE_SECONDS, "attempt": row["attempt"] + 1, "error": None}
            db.execute("UPDATE master_renders SET state='running',lease=?,expires=?,attempt=?,error=NULL WHERE id=?",
                       (job["lease"], job["expires"], job["attempt"], job["id"]))
            return job

    def _current(self, db, job):
        row = db.execute("SELECT * FROM master_renders WHERE id=?", (job["id"],)).fetchone()
        return row is not None and dict(row) == job and job["state"] == "running" and job["expires"] > self.clock()

    def _approval(self, db, job):
        try:
            approval = self.edits.store.require_edit_approval(db, self._job_scope(job), job["revision"])
        except EditError:
            raise MasterError("master_stale") from None
        if approval["id"] != job["approval_id"]:
            raise MasterError("master_stale")

    def inputs(self, job):
        with self.db.transaction() as db:
            if not self._current(db, job):
                raise MasterError("master_expired")
            self._approval(db, job)
            scope = self._job_scope(job)
            manifest = self._manifest(db, scope, job["revision"])
            return manifest, self._source_job(db, scope, manifest)

    def fail(self, job, code):
        with self.db.transaction() as db:
            if self._current(db, job):
                db.execute("UPDATE master_renders SET state='failed',lease=NULL,expires=NULL,error=? WHERE id=?",
                           (code, job["id"]))

    def publish(self, job, video):
        scope = self._job_scope(job)
        artifact = self.edits._store_object(video)
        try:
            with self.db.transaction() as db:
                if not self._current(db, job):
                    raise MasterError("master_expired")
                self._approval(db, job)
                if not self._allowance(scope).allowed:
                    raise MasterError("master_allowance_exhausted")
                self.entitlements.usage.append_master_consumption(scope[0], reference=job["id"])
                if job["expires"] <= self.clock():
                    raise MasterError("master_expired")
                db.execute("UPDATE master_renders SET state='ready',lease=NULL,expires=NULL,artifact=? WHERE id=?",
                           (json.dumps(artifact), job["id"]))
        except BaseException:
            self.edits.videos.remove(artifact["key"])
            raise

    def _ready(self, principal, project_id, job_id):
        scope = self._scope(principal, project_id)
        with self.db.transaction() as db:
            if self.edits.store._live(db, *scope) is None:
                raise MasterError("not_found")
            row = db.execute("SELECT * FROM master_renders WHERE id=? AND project_id=? AND state='ready'",
                             (job_id, project_id)).fetchone()
            if row is None:
                raise MasterError("not_found")
            return dict(row)

    def download(self, principal, project_id, job_id):
        artifact = json.loads(self._ready(principal, project_id, job_id)["artifact"])
        try:
            stream = self.edits.videos.finalized_path(artifact["key"]).open("rb")
        except OSError:
            raise MasterError("not_found") from None
        if os.fstat(stream.fileno()).st_size != artifact["bytes"]:
            stream.close()
            raise MasterError("not_found")
        return stream, artifact["bytes"]

    def verified_object(self, info):
        path = self.edits.videos.finalized_path(info["key"])
        if path.stat().st_size != info["bytes"] or file_digest(path) != info["sha256"]:
            raise MasterError("master_failed")
        return Path(path)

"""Render project masters without model calls or network rendering."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
from pathlib import Path
from time import sleep

from .cuts import media_duration
from .edit_worker import Engine, _extract_archive
from .edits import file_digest
from .masters import MasterError


class Worker:
    def __init__(self, masters):
        self.masters = masters

    def run_once(self):
        job = self.masters.claim()
        if job is None:
            return False
        try:
            manifest, source_job = self.masters.inputs(job)
            with self.masters.edits.workspace() as workspace:
                directory = Path(workspace)
                budget = max(1, job["expires"] - self.masters.clock() - 15)
                if job["mode"] == "plan":
                    archive = self.masters._archive(source_job)
                    if archive is None:
                        raise MasterError("master_failed")
                    _, info = archive
                    _extract_archive(self.masters.verified_object(info), directory)
                    if file_digest(directory / "plan.json") != manifest["plan_sha256"]:
                        raise MasterError("master_failed")
                    cut = self.masters.edits._cut_media(self.masters._job_scope(job), manifest["cut_revision"])
                    if file_digest(cut) != manifest["cut_sha256"]:
                        raise MasterError("master_failed")
                    pin = json.loads(source_job["style_pin"])
                    snapshot = {**pin, "guidance": json.loads(source_job["guidance"]),
                                "guidance_digest": source_job["guidance_digest"],
                                "instructions_digest": source_job["instructions_digest"]}
                    operations = json.loads(source_job["applied_operations"] or "[]")
                    _, video = Engine().render_only(source_job, cut, snapshot, directory, budget, operations)
                else:
                    preview = self.masters.verified_object(manifest["artifact"])
                    video = directory / "master.mp4"
                    subprocess.run(["ffmpeg", "-v", "error", "-protocol_whitelist", "file",
                                    "-i", str(preview), "-map", "0:v:0", "-map", "0:a:0",
                                    "-c", "copy", "-movflags", "+faststart", str(video)],
                                   check=True, timeout=min(120, budget), stdin=subprocess.DEVNULL,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   env={"PATH": os.environ.get("PATH", os.defpath)})
                if abs(media_duration(video) - manifest["video_s"]) > 0.25:
                    raise MasterError("master_failed")
                self.masters.publish(job, video)
        except MasterError as error:
            self.masters.fail(job, error.code)
        except Exception:
            # Provider, project and filesystem details never go into the public job error.
            self.masters.fail(job, "master_failed")
        return True


def main(argv=None):
    from .api.app import Composition
    from .config import Config

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args(argv)
    parts = Composition.build(Config.from_env())
    try:
        worker = Worker(parts.masters)
        if args.once:
            worker.run_once()
        else:
            while True:
                if not worker.run_once():
                    sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        parts.close()


if __name__ == "__main__":
    main()

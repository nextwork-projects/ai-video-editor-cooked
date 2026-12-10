"""Portable cut-only EDL and exact styled caption timing."""
from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import zipfile
from pathlib import Path

from .masters import MasterError

EXPORT_SCRIPT = (Path(__file__).resolve().parents[1] / "plugins" / "ai-editor" /
                 "skills" / "style-edit" / "scripts" / "export_nle.py")


def editor_bundle(cut, plan=None):
    spec = importlib.util.spec_from_file_location("cooked_export_nle", EXPORT_SCRIPT)
    writer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(writer)
    fps = cut["source_fps"]
    frames = [[round(start * fps), round(end * fps)] for start, end in cut["timeline"]]
    context = writer.ctx_timing({"fps": fps, "frames": frames, "name": "Kembar cut",
                                 "meta": {}, "source": Path("original-take")})
    if len(context["segs"]) > 999:
        # CMX3600 event indices have three digits.
        raise MasterError("export_unavailable")
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("cut.edl", writer.edl(context))
        instructions = ("Relink the EDL to the original take. Its source clock starts at 00:00:00:00.\n"
                        "The EDL contains cuts; overlays, effects, and framing are baked into the MP4 master.\n")
        if ((cut.get("provenance") or {}).get("mirror") or {}).get("flipped"):
            instructions += "Apply horizontal flip to the source clips to match the master.\n"
        if plan is not None:
            caption_fps = plan["fps"]
            caption_context = {"plan": plan, "f": lambda t: round(t * caption_fps)}
            captions = writer.captions(caption_context)
            if captions:
                archive.writestr("captions.srt", writer.srt(captions, caption_fps))
        else:
            instructions += "This older master has no archived styled caption plan.\n"
        archive.writestr("README.txt", instructions)
    return output.getvalue()


def export_for(masters, principal, project_id, job_id):
    row = masters._ready(principal, project_id, job_id)
    scope = masters._job_scope(row)
    try:
        with masters.db.transaction() as db:
            manifest = masters._manifest(db, scope, row["revision"])
            source = masters._source_job(db, scope, manifest)
        cut = json.loads(source["cut_manifest"])
        plan = None
        if archive := masters._archive(source):
            path, _ = archive
            with zipfile.ZipFile(path) as packaged, packaged.open("plan.json") as file:
                limit = 20 * 1024 * 1024
                data = file.read(limit + 1)
                if len(data) > limit or hashlib.sha256(data).hexdigest() != manifest["plan_sha256"]:
                    raise MasterError("export_unavailable")
                plan = json.loads(data)
        return editor_bundle(cut, plan)
    except (OSError, KeyError, TypeError, ValueError, zipfile.BadZipFile):
        raise MasterError("export_unavailable") from None

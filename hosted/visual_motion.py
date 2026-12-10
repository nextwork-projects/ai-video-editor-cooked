"""Author word-timed motion from the take's own frames and run Cooked's clip gates."""
from __future__ import annotations

import html
import json
import re
import shutil
import sys
from pathlib import Path

from .visual_prep import PLUGIN, token

SKILL = PLUGIN / "skills" / "motion"
SCRIPTS = SKILL / "scripts"


def composition(beat, look, frames, motion):
    """Build a different shot sequence and timing for each selected beat."""
    # fill_template writes WORDS into a script context. It only needs the clock here,
    # so private caption text stays out of the executable source.
    clock = {"words": [{"w": "", "t": w["t"]} for w in beat["words"]]}
    colors = {k: look[k] if re.fullmatch(r"#[0-9a-fA-F]{6}", str(look[k]))
              else motion.DEFAULT_LOOK[k] for k in ("ground", "ink")}
    page = motion.fill_template({**beat, **clock}, colors)
    # A wide band with a continuous camera push on the real image. Later phrases
    # bring in new images in the same position, on their own words.
    shots, timeline = [], []
    for index, (path, at) in enumerate(frames):
        src = html.escape(path, quote=True)
        shots.append(f'<img id="shot-{index}" src="{src}" alt="">')
        tween = min(0.45, (frames[index + 1][1] - at) * 0.8) if index + 1 < len(frames) else 0.45
        tween = round(min(tween, beat["dur"] - at - 0.26), 2)
        timeline.append(f'tl.to("#shot-{index}", {{opacity:1, duration:{tween}, ease:"sine.inOut"}}, {at});')
        end = frames[index + 1][1] + 0.32 if index + 1 < len(frames) else beat["dur"] - 0.06
        duration = round(min(end, beat["dur"] - 0.06) - at, 2)
        timeline.append(f'tl.fromTo("#shot-{index}", {{scale:1}}, '
                        f'{{scale:1.12, duration:{duration}, ease:"none", immediateRender:false}}, {at});')
    return (page.replace("</style>", """
      #scene { inset: 0; overflow: hidden; }
      #scene img { position: absolute; left: 0; top: 0; width: 100%; height: 100%;
                   object-fit: cover; object-position: center 35%; opacity: 0; }
    </style>""")
        .replace("</div></div></div>", "\n".join(shots) + "\n</div></div></div>", 1)
        .replace('window.__timelines["' + beat["id"] + '"] = tl;',
                 "\n      ".join(timeline) + '\n      window.__timelines["' + beat["id"] + '"] = tl;'))


def promote(beats, words, style, directory, command, dump, plan, shared):
    """Pre-render supported moving beats. A failed clip leaves its original template."""
    if (style.get("layout") or {}).get("mode", "overlay") != "overlay":
        return beats
    if not any(v.get("type") in ("notes", "progress") for v in beats):
        return beats
    gsap = shared / "motion" / "node_modules" / "gsap" / "dist" / "gsap.min.js"
    cli = shared / "motion" / "node_modules" / ".bin" / "hyperframes"
    if not gsap.is_file() or not cli.is_file():
        return beats
    from importlib import import_module
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    motion = import_module("motion")
    cfg = motion.motion_cfg(style)
    types = tuple(t for t in motion.allowed_types(cfg) if t in ("notes", "progress"))
    if not types or not cfg["amount"]:
        return beats
    face_file = directory / "face.json"
    face = json.loads(face_file.read_text()) if face_file.exists() else None
    selected = motion.beats_for(beats, words, max_n=3, types=types, amount=cfg["amount"], face=face)
    if not selected:
        return beats
    (directory / "motion").symlink_to(shared / "motion", target_is_directory=True)
    root = directory / "motion-clips"
    root.mkdir()
    look = motion.look_for(style)
    for key in ("ground", "ink"):
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", str(look[key])):
            look[key] = motion.DEFAULT_LOOK[key]
    dump(root / "beats.json", {"look": look})
    realized = list(beats)
    for beat in selected:
        if beat.get("promoted") or beat["dur"] < 1.5:
            continue
        beat = {**beat, "dur": min(beat["dur"], 9)}
        clip = root / beat["id"]
        assets = clip / "assets"
        assets.mkdir(parents=True)
        shutil.copyfile(gsap, assets / gsap.name)
        shutil.copyfile(SKILL / "template" / "hyperframes.json", clip / "hyperframes.json")
        if beat["type"] == "notes":
            cues = []
            for line in beat["props"].get("lines", []):
                if not isinstance(line, dict) or not line.get("word"):
                    continue
                hits = [w["start"] for w in words if w["start"] >= beat["start"] - 1e-6
                        and token(w["text"]) == token(line["word"])]
                nth = line.get("nth", 1)
                if len(hits) >= nth:
                    cues.append(round(hits[nth - 1] - beat["start"], 2))
        else:
            cues = [0.0, round(beat["dur"] * 0.33, 2), round(beat["dur"] * 0.66, 2)]
        cues = [0.0, *sorted({t for t in cues if 0.42 <= t <= beat["dur"] - 0.78})]
        frames = []
        for index, at in enumerate(cues):
            target = assets / f"shot-{index}.jpg"
            actual = min(words[-1]["end"] - 0.05, beat["start"] + at + 0.10)
            if plan.frame_at(directory / "cut.mp4", max(0, actual), target):
                frames.append((f"assets/{target.name}", at))
        if len(frames) < 2 or frames[0][1] != 0:
            continue
        (clip / "index.html").write_text(composition(beat, look, frames, motion), encoding="utf-8")
        # Clip gate receives timing, duration and geometry. It has no use for captions.
        dump(clip / "beat.json", {"dur": beat["dur"], "size": beat["size"]})
        try:
            command(sys.executable, SCRIPTS / "motion.py", "check", clip, max_seconds=65)
        except Exception as exc:
            # A failed optional render must not hide an earlier successful clip.
            print(f"motion clip kept its template: {type(exc).__name__}", file=sys.stderr)
            continue
        video = clip / "renders" / "clip.mp4"
        gate = clip / "gates.json"
        if not video.is_file() or not gate.is_file() or json.loads(gate.read_text()).get("pass") is not True:
            continue
        dst = directory / "images" / f"motion-{beat['id']}.mp4"
        dst.parent.mkdir(exist_ok=True)
        shutil.copyfile(video, dst)
        realized[beat["i"]] = motion.placed_beat(beats[beat["i"]], beat, f"images/{dst.name}", 0, 0)
    return realized

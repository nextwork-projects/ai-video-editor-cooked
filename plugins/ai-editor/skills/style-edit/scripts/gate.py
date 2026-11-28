#!/usr/bin/env python3
"""The seven checks a draft must pass before it reaches the review page. Stdlib + ffmpeg/ffprobe.

    python3 gate.py run edits/NAME [--video render.mp4] [--plan plan.json] [--scene]
                        [--skip-check NAME --why "<reason>"] ...      exit 1 when a check that was not skipped fails
    python3 gate.py demo                                               self-check on a generated 3 s clip

review.py runs it on every edit draft (`start`, `round`, `alt`) and refuses to post one that fails, unless that
check is skipped with --skip-check NAME --why "...", which is recorded on the round.

What is on screen comes from the plan the render was built from (plan.json: cards, texts, captions, zooms), or, when
the draft is not that plan's render, from scene.json (every item, in canvas px). The checks:

  safe_zone     every caption, title, card, CTA and inset clip inside the frame's safe zone: 9:16 x 30-1010,
                y 150-1640 (on 1080x1920, scaled); other shapes 5% each side (title safe)
  face          no card, title, image or inset clip over the speaker's head (face.json, moved by the zooms); a box
                that starts under the chin is fine
  glitches      every frame of the render at its own fps (64x36 grey): black frames, one-frame flashes, and frames
                that repeat while cut.mp4 behind them moves (a freeze). Frames under a full-frame picture are not
                freeze-checked (a still there is planned)
  audio         exactly one audio stream, as long as the video (within one frame), true peak at or under 0 dBTP,
                and, when taste.json sets sound.lufs, loudness within LUFS_TOL of it (without it the loudness is the
                user's call, style-edit step 7: noted, never failed)
  repeated_image  the same picture file, or a near copy (64-bit dHash, Hamming <= DHASH_SAME), shown twice
  text_size     captions at taste.json captions.size_pct (within SIZE_TOL); no caption, title or text under
                MIN_TEXT of the frame's long side; no text card's words under check.py LABEL_MIN px
  rules         the taste.json settings the draft should obey: captions.*, zoom.per_min, zoom.kind,
                cut.max_pause_wide (a wide take) / cut.max_pause (a tall one); and the render not older than the
                plan it is read against

Writes edits/NAME/check.json "draft": {"video", "line", "checks": {name: {"ok", "findings", "skipped"?}}} and a
still per failure (edits/NAME/check/<check>-<n>.jpg, the problem boxed in red, the head in yellow).
"""
import argparse
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2] / "lib"))
from check import LABEL_MIN, TEXT_ANIMS, on_screen, text_sizes  # noqa: E402
from plan import head_during  # noqa: E402
from quality import BLACK_SD, BLACK_V, FLASH_BACK, FLASH_D, FOOTAGE_MOVING, FREEZE_D, FREEZE_RUN, LUFS_TARGET, TP_FAIL, loudness  # noqa: E402

CHECKS = ("safe_zone", "face", "glitches", "audio", "repeated_image", "text_size", "rules")
SAFE_916 = (30, 150, 1010, 1640)   # px on 1080x1920: the app's buttons, caption and handle sit outside it
SAFE_PCT = 5                        # % each side on any other shape (title safe)
EDGE_PX = 2                         # px a box may pass the safe line (rounding)
FULL = 0.9                          # an item drawing over this share of the frame is the picture, not a box on it
FACE_SHARE = 0.05                   # a box over this share of the head's area covers it
CHIN = 0.02                         # a box starting this share of the height above the chin still counts as under it
LUFS_TOL = 3.0                      # LU off the target. 3 LU is about the step a listener hears as a volume change
SIZE_TOL = 0.15                     # % of the long side: plan.py writes the taste value as it is; a re-plan rounds
MIN_TEXT = 0.022                    # 2.2% of the long side (42 px on 1920): smaller is unreadable on a phone
DHASH_SAME = 6                      # bits of 64: the same picture resized or re-encoded differs by 0-4
PAUSE_TOL = 0.25                    # s past the taste's pause: a word's own padding never adds this much
ZOOM_SLACK = 1.25                   # plan.py adds zoom changes in long quiet stretches past per_min
FREEZE_MAX = 2                      # 0-255: a repeated frame changes no pixel by more than this at 160x90 (encoded
                                    # duplicates: 0-1; a darkened, blurred backdrop under a held graphic: 3-6). A small
                                    # inset of the speaker changes some pixel by 10-90, which the 64x36 mean cannot see
FINE = (160, 90)
EDGE_S = 0.5                        # no cut.mp4 behind: black at the very start or end is a fade, not a fault
STILLS_PER_CHECK = 3


def F(t, what, fix, box=None, head=None):
    return {"t": None if t is None else round(t, 2), "what": what, "fix": fix,
            **({"box": [round(v) for v in box]} if box else {}), **({"head": [round(v) for v in head]} if head else {})}


def jload(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def probe(video):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,r_frame_rate,duration",
                          "-show_entries", "format=duration", "-of", "json", str(video)], capture_output=True, text=True).stdout
    return json.loads(out or "{}")


# ---------------------------------------------------------------- what is on screen

def text_box(it):
    """A text item's drawn box (x0, y0, x1, y1) px: its lines wrapped at w, 0.55 em a character."""
    size, w = float(it.get("size") or 40), float(it.get("w") or 800)
    lines = str(it.get("text") or "").split("\n")
    em = 0.55 * size
    n = sum(max(1, math.ceil(len(ln) * em / w)) for ln in lines)
    tw = min(w, max(len(ln) for ln in lines) * em)
    pad = (it.get("box") or {}).get("pad") or 0
    px, py = (pad, pad) if isinstance(pad, (int, float)) else pad
    th = n * size * float(it.get("line_height") or 1.15) + 2 * py
    tw += 2 * px
    x, y, align = float(it["x"]), float(it["y"]), it.get("align") or "center"
    x0 = x - w / 2 if align == "left" else x + w / 2 - tw if align == "right" else x - tw / 2
    return (x0, y - th / 2, x0 + tw, y + th / 2)


def item_box(it):
    x, y, w, h = (float(it.get(k) or 0) for k in ("x", "y", "w", "h"))
    return (x - w / 2, y - h / 2, x + w / 2, y + h / 2)


def full_frame(b, W, H):
    vis = max(0, min(b[2], W) - max(b[0], 0)) * max(0, min(b[3], H) - max(b[1], 0))
    return vis >= FULL * W * H


def caption_box(style, pages, W, H):
    """The caption band: centred at y_pct, size_pct of the long side, max_lines lines, the longest page's width."""
    fs = float(style.get("size_pct") or 6) / 100 * max(W, H)
    lines = max([int(p.get("lines") or 1) for p in pages] + [int(style.get("max_lines") or 1)])
    longest = max([len(str(p.get("text") or "")) for p in pages] + [1])
    tw = min(float(style.get("width_pct") or 86) / 100 * W, longest * 0.55 * fs)
    cy = float(style.get("y_pct") or 70) / 100 * H
    return (W / 2 - tw / 2, cy - lines * fs * 0.6, W / 2 + tw / 2, cy + lines * fs * 0.6)


def from_plan(plan, W, H):
    """Plan cards, texts and captions as on-screen items, px (W x H: the plan's frame, else the render's)."""
    sys.path.insert(0, str(HERE.parents[2] / "lib" / "ai_editor"))
    from scene import text_items
    out = []
    for c in plan.get("cards") or []:
        if not c.get("box") or "start" not in c:
            continue
        b = [v / 100 * s for v, s in zip(c["box"], (W, H, W, H))]
        a = c.get("anim") or {}
        src = c.get("src") or (a.get("props") or {}).get("src")
        full = c.get("layout") == "scene" or full_frame((b[0], b[1], b[0] + b[2], b[1] + b[3]), W, H)
        out.append({"kind": "card", "name": f"'{c.get('trigger_word', '')}' {src or a.get('type') or 'card'}", "start": c["start"],
                    "end": c["end"], "box": (b[0], b[1], b[0] + b[2], b[1] + b[3]), "src": src, "full": full,
                    "spread": a.get("type") == "logo_cluster", "anim": a if a.get("type") in TEXT_ANIMS else None,
                    "px": (b[2], b[3])})
    for x in plan.get("texts") or []:
        try:
            got = text_items(x, W, H)
        except (KeyError, TypeError, ValueError):   # a text with no size or place: Texts.tsx draws nothing either
            got = []
        for it in got:
            if it["type"] == "text":
                b = text_box(it)
                if x.get("kind") in ("title", "cta"):   # Texts.tsx: its top edge at y_pct (scene.text_items centres it there)
                    b = (b[0], x["y_pct"] / 100 * H, b[2], x["y_pct"] / 100 * H + b[3] - b[1])
                out.append({"kind": "text", "name": f"{x.get('kind')} '{str(it['text'])[:30]}'", "start": it["start"], "end": it["end"],
                            "box": b, "size": it["size"]})
    cap = plan.get("captions") or {}
    style = cap.get("style") or {}
    chunks = cap.get("chunks") or []
    if style.get("present", True) and chunks:
        out.append({"kind": "caption", "name": "captions", "start": chunks[0]["start"], "end": chunks[-1]["end"],
                    "box": caption_box(style, chunks, W, H), "style": style})
    return out


def from_scene(sc):
    """scene.json items, px. The first visual track's clips are the footage."""
    W, H = sc["width"], sc["height"]
    assets, out, first = sc.get("assets") or {}, [], True
    for tr in sc.get("tracks") or []:
        if tr.get("hidden") or tr.get("kind") not in ("visual", "captions"):
            continue
        for it in tr.get("items") or []:
            typ, name = it.get("type"), str(it.get("name") or it.get("type"))
            if typ == "captions":
                st = it.get("style") or {}
                if st.get("present", True) is not False:
                    out.append({"kind": "caption", "name": "captions", "start": it["start"], "end": it["end"],
                                "box": caption_box(st, it.get("pages") or [], W, H), "style": st})
                continue
            if tr["kind"] != "visual" or typ in ("audio", None):
                continue
            # ponytail: the item's base box; keyframed x/y/w/h/scale moves are not followed
            b = text_box(it) if typ == "text" else item_box(it)
            src = (assets.get(it.get("asset")) or {}).get("src") or it.get("src") or ((it.get("card") or {}).get("src"))
            full = typ != "text" and full_frame(b, W, H)
            out.append({"kind": {"text": "text", "card": "card", "shape": "shape"}.get(typ, "picture" if typ == "image" else "clip"),
                        "name": name[:40], "start": it["start"], "end": it["end"], "box": b, "src": src, "full": full,
                        "footage": first and typ == "video", "size": it.get("size") if typ == "text" else None,
                        "image": typ == "image" or (typ == "card" and src and not str(src).endswith((".json", ".mp4", ".mov"))),
                        "anim": ((it.get("card") or {}).get("anim") if ((it.get("card") or {}).get("anim") or {}).get("type") in TEXT_ANIMS else None),
                        "px": (b[2] - b[0], b[3] - b[1])})
        if tr.get("kind") == "visual":
            first = False
    return out


def draft_source(edit, plan_path, video, scene=False):
    """('scene', scene.json) for a scene draft (--scene, or a video under <edit>/exports/, which only the scene's export
    writes); else ('plan', plan.json), the plan the render was built from; (None, None) when neither is there."""
    plan, sc = jload(plan_path), jload(edit / "scene.json")
    exported = video is not None and (edit / "exports").resolve() in Path(video).resolve().parents
    if sc and (scene or exported or not plan):
        return "scene", sc
    return ("plan", plan) if plan else (None, None)


# ---------------------------------------------------------------- checks

def safe_rect(W, H):
    if H > W:
        return tuple(v * s for v, s in zip(SAFE_916, (W / 1080, H / 1920, W / 1080, H / 1920)))
    return (SAFE_PCT / 100 * W, SAFE_PCT / 100 * H, W - SAFE_PCT / 100 * W, H - SAFE_PCT / 100 * H)


def check_safe(items, W, H):
    l, t, r, b = safe_rect(W, H)
    out = []
    for it in items:
        if it.get("full") or it.get("footage") or it.get("spread") or it["kind"] == "shape":
            continue
        x0, y0, x1, y1 = it["box"]
        over = [s for s, bad in (("left", x0 < l - EDGE_PX), ("top", y0 < t - EDGE_PX), ("right", x1 > r + EDGE_PX),
                                 ("bottom", y1 > b + EDGE_PX)) if bad]
        if over:
            out.append(F(it["start"] + 0.3 if it["kind"] != "caption" else it["start"] + 1,
                         f"{it['name']} ({it['kind']}) at x {x0:.0f}-{x1:.0f}, y {y0:.0f}-{y1:.0f} reaches past the safe zone's "
                         f"{', '.join(over)} (x {l:.0f}-{r:.0f}, y {t:.0f}-{b:.0f})",
                         "move or shrink it inside the safe zone (visuals.json box, captions y_pct, scene.py set x/y/w), then render again",
                         box=it["box"]))
    return out


def head_px(face, t0, t1, plan, W, H):
    heads = [{"t": h["t"], "box": (on_screen(h["box"], h["t"], plan) if plan else h["box"]) if h.get("box") else None}
             for h in (face or {}).get("heads") or []]
    hd = head_during(heads, face.get("step_s", 0.5), t0, t1) if heads else None
    return None if not hd else (hd[0] / 100 * W, hd[1] / 100 * H, hd[2] / 100 * W, hd[3] / 100 * H)


def check_face(items, face, plan, W, H):
    if not face:
        return [], "no face.json (face.py makes it): nothing to check against"
    out = []
    fulls = [i for i in items if i.get("full") and not i.get("footage")]
    for it in items:
        if it["kind"] in ("caption", "shape") or it.get("full") or it.get("footage") or it.get("spread"):
            continue
        if any(f["start"] <= it["start"] and it["end"] <= f["end"] for f in fulls):
            continue   # a full-frame picture is up: the head is not on screen
        hd = head_px(face, it["start"], it["end"], plan, W, H)
        if not hd:
            continue
        x0, y0, x1, y1 = it["box"]
        if y0 >= hd[3] - CHIN * H:
            continue   # under the chin
        ov = max(0, min(x1, hd[2]) - max(x0, hd[0])) * max(0, min(y1, hd[3]) - max(y0, hd[1]))
        area = (hd[2] - hd[0]) * (hd[3] - hd[1])
        if area and ov / area > FACE_SHARE:
            out.append(F(it["start"] + 0.3, f"{it['name']} ({it['kind']}) covers {ov / area:.0%} of the head "
                         f"(head y {hd[1]:.0f}-{hd[3]:.0f}, box y {y0:.0f}-{y1:.0f})",
                         "move it beside, above or under the head, or make it smaller (plan.py avoid_heads with face.json; "
                         "scene.py set y), then render again", box=it["box"], head=hd))
    return out, None


def grey_frames(video, fps, size=(64, 36)):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-map", "0:v:0", "-vf",
                          f"fps={fps},scale={size[0]}:{size[1]}:flags=area,format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout
    n = size[0] * size[1]
    return [raw[i:i + n] for i in range(0, len(raw) - n + 1, n)]


def gap(a, b):
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


def dark(f):
    m = sum(f) / len(f)
    return m < BLACK_V and math.sqrt(sum((x - m) ** 2 for x in f) / len(f)) < BLACK_SD


def frame_faults(fr, fb=None, hidden=(), fine=None):
    """{"black": [(first, n)], "flash": [i], "freeze": [(first, n)]} on grey frames: fr the render, fb the cut behind
    it (None: no freeze check, and the footage counts as never dark and never changing). fine: the render's frames at
    FINE size; a frame repeats only when no pixel there changed more than FREEZE_MAX."""
    n = len(fr) if fb is None else min(len(fr), len(fb))
    d_r = [0.0] + [gap(fr[i - 1], fr[i]) for i in range(1, n)]
    d_b = [0.0] + [gap(fb[i - 1], fb[i]) for i in range(1, n)] if fb else [0.0] * n
    flash = []
    for i in range(1, n - 1):
        side = min(d_r[i], d_r[i + 1])
        if side >= FLASH_D and gap(fr[i - 1], fr[i + 1]) < FLASH_BACK * side and min(d_b[i], d_b[i + 1]) < side / 2:
            flash.append(i)
    black, freeze, run, frun = [], [], None, None
    for i in range(n + 1):
        bad = i < n and dark(fr[i]) and not (fb and dark(fb[i]))
        if bad:
            run = run or [i, 0]
            run[1] += 1
        elif run:
            black.append(tuple(run))
            run = None
        stuck = fb is not None and 0 < i < n and i not in hidden and d_r[i] < FREEZE_D and d_b[i] > FOOTAGE_MOVING and (
            fine is None or i >= len(fine) or max(abs(x - y) for x, y in zip(fine[i - 1], fine[i])) <= FREEZE_MAX)
        if stuck:
            frun = frun or [i, 0]
            frun[1] += 1
        elif frun:
            if frun[1] >= FREEZE_RUN:
                freeze.append(tuple(frun))
            frun = None
    return {"black": black, "flash": flash, "freeze": freeze}


def check_glitches(video, edit, plan_or_scene, items, fps):
    fr = grey_frames(video, fps)
    if not fr:
        return [F(None, "no frames could be read from the render", "render again")], None
    cut, note = edit / "cut.mp4", None
    fb = grey_frames(cut, fps) if cut.is_file() else None
    if fb and abs(len(fb) - len(fr)) > fps / 2:
        fb, note = None, f"cut.mp4 is {len(fb) / fps:.1f} s and the render {len(fr) / fps:.1f} s: freezes not checked"
    elif not fb:
        note = "no cut.mp4 behind the render: freezes not checked"
    hidden = {k for it in items if it.get("full") and not it.get("footage")
              for k in range(int(it["start"] * fps), int(it["end"] * fps) + 2)}
    got = frame_faults(fr, fb, hidden, grey_frames(video, fps, FINE) if fb else None)
    out, n = [], len(fr)
    for a, m in got["black"]:
        if fb is None and (a < EDGE_S * fps or a + m > n - EDGE_S * fps):
            continue
        out.append(F(a / fps, f"{m} black frame(s) at {a / fps:.2f} s while the footage has picture",
                     "a clip or card ends a frame early or starts late, or the cut has a gap: look at those frames, render again"))
    for i in got["flash"]:
        out.append(F(i / fps, f"frame {i} ({i / fps:.2f} s) shows for one frame: it differs from the frames on both sides, "
                     "which match each other", "something is on screen for one frame (an item's first or last frame off by one, "
                     "a missing from-state): look at that frame and the two round it, render again"))
    for a, m in got["freeze"]:
        out.append(F(a / fps, f"the render repeats {m} frame(s) at {a / fps:.2f} s while cut.mp4 moves",
                     "render again; if it stays, re-encode cut.mp4 with a keyframe every 15 frames and check the take for dropped frames"))
    return out, note


def check_audio(video, fps, taste):
    m = probe(video)
    vs = [s for s in m.get("streams") or [] if s.get("codec_type") == "video"]
    aus = [s for s in m.get("streams") or [] if s.get("codec_type") == "audio"]
    out, note = [], None
    if len(aus) != 1:
        out.append(F(None, f"{len(aus)} audio streams, not 1", "mux exactly one audio stream (ffmpeg -map 0:v:0 -map 0:a:0)"))
    if aus and vs:
        dv, da = float(vs[0].get("duration") or 0), float(aus[0].get("duration") or 0)
        if dv and da and abs(dv - da) > 1 / fps + 0.005:
            out.append(F(min(dv, da), f"audio {da:.3f} s, video {dv:.3f} s: {abs(dv - da) * 1000:.0f} ms apart (over one frame)",
                         "render again; if the music or a sound runs past the end, trim it to the video (-shortest)"))
    if aus:
        lufs, tp = loudness(video)
        target = (taste.get("sound") or {}).get("lufs")
        if tp is not None and tp > TP_FAIL:
            out.append(F(None, f"true peak {tp:+.1f} dBTP: the audio clips", f"python3 {HERE / 'quality.py'} normalize {video} "
                         "(one gain, peak held under -1 dBTP), or lower the music bed"))
        if lufs is not None and target is not None and abs(lufs - float(target)) > LUFS_TOL:
            out.append(F(None, f"loudness {lufs:.1f} LUFS, your taste is {float(target):.0f} (within {LUFS_TOL:.0f})",
                         f"python3 {HERE / 'quality.py'} normalize {video} (that brings it to {LUFS_TARGET:.0f}), or change sound.lufs"))
        elif lufs is not None and target is None:   # style-edit step 7 asks the user; leaving it as recorded is the default
            note = f"loudness {lufs:.1f} LUFS; no sound.lufs in taste.json, so only clipping is checked"
    return out, note


def dhash(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-frames:v", "1", "-vf", "scale=9:8:flags=area,format=gray",
                          "-f", "rawvideo", "-"], capture_output=True).stdout
    if len(raw) != 72:
        return None
    return sum(1 << (r * 8 + c) for r in range(8) for c in range(8) if raw[r * 9 + c] > raw[r * 9 + c + 1])


def check_repeats(items, edit):
    shown = []
    for it in sorted((i for i in items if i.get("src") and (i.get("image") or str(i["src"]).lower().endswith(
            (".png", ".jpg", ".jpeg", ".webp", ".gif", ".avif")))), key=lambda i: i["start"]):
        p = Path(it["src"]) if Path(it["src"]).is_absolute() else edit / it["src"]
        prev = next((s for s in shown if s["path"] == p), None)
        if prev and it["start"] - prev["end"] < 0.1:   # a split clip of one picture: one showing
            prev["end"] = max(prev["end"], it["end"])
            continue
        shown.append({"path": p, "start": it["start"], "end": it["end"], "box": it["box"], "name": it["name"],
                      "hash": dhash(p) if p.is_file() else None})
    out = []
    for i, b in enumerate(shown):
        for a in shown[:i]:
            same = a["path"] == b["path"]
            near = a["hash"] is not None and b["hash"] is not None and bin(a["hash"] ^ b["hash"]).count("1") <= DHASH_SAME
            if same or near:
                out.append(F(b["start"] + 0.3, f"{b['path'].name} at {b['start']:.1f} s " + ("is the same file as" if same else
                             "is a near copy of") + f" {a['path'].name} at {a['start']:.1f} s",
                             "show another picture there (a capture, a logo, the user's own image), or drop one of them", box=b["box"]))
                break
    return out


def check_text(items, taste, W, H):
    out, long_side = [], max(W, H)
    want = (taste.get("captions") or {}).get("size_pct")
    for it in items:
        if it["kind"] == "caption":
            got = float(it["style"].get("size_pct") or 0)
            if want is not None and abs(got - float(want)) > SIZE_TOL:
                out.append(F(it["start"] + 1, f"captions at {got}% of the long side, your taste is {want}%",
                             f"plan again (plan.py reads taste.json captions.size_pct), or set the captions item's style.size_pct to {want}",
                             box=it["box"]))
            if got and got / 100 < MIN_TEXT:
                out.append(F(it["start"] + 1, f"captions at {got}% ({got / 100 * long_side:.0f} px): under {MIN_TEXT:.1%} of the long side",
                             "bigger captions (taste.json captions.size_pct)", box=it["box"]))
        elif it["kind"] == "text" and it.get("size") and round(float(it["size"])) < round(MIN_TEXT * long_side):
            out.append(F(it["start"] + 0.3, f"{it['name']} at {float(it['size']):.0f} px, under {MIN_TEXT * long_side:.0f} px "
                         f"({MIN_TEXT:.1%} of the long side): unreadable on a phone", "make the text bigger", box=it["box"]))
        elif it.get("anim") and it.get("px"):
            for what, px in text_sizes(it["anim"], *it["px"]):
                if px < LABEL_MIN:
                    out.append(F(it["start"] + 0.3, f"{it['name']} {what} drawn at {px:.0f} px, under {LABEL_MIN} px",
                                 "fewer words on the card, or a bigger box", box=it["box"]))
    return out


def pauses(words):
    ws = [w for w in words or [] if isinstance(w, dict) and w.get("type", "word") == "word" and "start" in w and "end" in w]
    return [(a["end"], b["start"] - a["end"]) for a, b in zip(ws, ws[1:])]


def zoom_count(src, data):
    """(zooms in, kinds): plan zooms that go in, or scene footage clips whose scale keys rise."""
    if src == "plan":
        zs = [z for z in data.get("zooms") or [] if float(z.get("scale") or 1) > 1.01]
        return len(zs), {z.get("kind") or "punch" for z in zs}
    n = 0
    for it in (data.get("tracks") or [{}])[0].get("items") or []:
        ks = [float(k[1]) for k in ((it.get("keys") or {}).get("scale") or [])]
        n += sum(1 for a, b in zip([1.0] + ks, ks) if b > a + 0.01)
    return n, set()


def check_rules(src, data, items, taste, edit, video, plan_path, dur, W, H):
    out = []
    caps = next((i for i in items if i["kind"] == "caption"), None)
    for k, v in (taste.get("captions") or {}).items():
        if not caps or isinstance(v, (dict, list)) or k not in caps["style"] or k == "size_pct":   # size: text_size
            continue
        got = caps["style"][k]
        same = abs(float(got) - float(v)) <= 0.05 if isinstance(v, (int, float)) and isinstance(got, (int, float)) else got == v
        if not same:
            out.append(F(None, f"captions.{k} is {got!r}, your taste is {v!r}", "plan again: plan.py reads taste.json"))
    z = taste.get("zoom") or {}
    n, kinds = zoom_count(src, data)
    if "per_min" in z:
        allowed = math.floor(float(z["per_min"]) * dur / 60 * ZOOM_SLACK + (0.5 if z["per_min"] else 0))
        if n > allowed:
            out.append(F(None, f"{n} zooms in {dur:.0f} s, your taste is {z['per_min']} a minute ({allowed} at most here)",
                         "plan again (plan.py reads zoom.per_min), or remove zooms"))
    if z.get("kind") and kinds - {z["kind"]}:
        out.append(F(None, f"zooms of kind {', '.join(sorted(kinds - {z['kind']}))}, your taste is {z['kind']}",
                     "plan again: plan.py reads zoom.kind"))
    cut = taste.get("cut") or {}
    m = probe(edit / "cut.mp4") if (edit / "cut.mp4").is_file() else {}
    v0 = next((s for s in m.get("streams") or [] if s.get("codec_type") == "video"), {})
    wide = (v0.get("width") or W) > (v0.get("height") or H)
    key = "max_pause_wide" if wide else "max_pause"
    if cut.get(key) is not None and (edit / "words.json").is_file():
        keep = [(k["start"], k["end"]) for k in (jload(edit / "keep.json") or []) if isinstance(k, dict) and "start" in k]
        long = [(t, g) for t, g in pauses(jload(edit / "words.json")) if g > float(cut[key]) + PAUSE_TOL
                and not any(a <= t <= b for a, b in keep)]
        if long:
            t, g = max(long, key=lambda x: x[1])
            out.append(F(t, f"{len(long)} pause(s) longer than your cut.{key} {cut[key]} s + {PAUSE_TOL} (longest {g:.2f} s at {t:.1f} s)",
                         "cut again (build_timeline.py reads cut.max_pause*), then render"))
    if src == "plan" and video and Path(video).is_file() and plan_path.is_file() and plan_path.stat().st_mtime > Path(video).stat().st_mtime + 1:
        out.append(F(None, f"{plan_path.name} changed after the render: the render does not show the plan these checks read",
                     "render again"))
    return out


# ---------------------------------------------------------------- run

def still(video, f, out):
    vf = []
    for k, colour in (("box", "red"), ("head", "yellow")):
        if f.get(k):
            x0, y0, x1, y1 = f[k]
            vf.append(f"drawbox=x={max(0, x0)}:y={max(0, y0)}:w={max(4, x1 - x0)}:h={max(4, y1 - y0)}:color={colour}@0.9:t=8")
    cmd = ["ffmpeg", "-v", "error", "-y", "-ss", f"{max(0, f['t'] or 0):.3f}", "-i", str(video), "-frames:v", "1",
           *(["-vf", ",".join(vf)] if vf else []), "-q:v", "3", str(out)]
    return subprocess.run(cmd, capture_output=True).returncode == 0 and out.exists()


def run(edit, video=None, plan_name="plan.json", skips=None, scene=False, write=True, items=True):
    """All seven checks on one draft. skips: {name: why}. items=False: a version whose plan is not known (another
    aspect, a trial reel with no --plan): only the render's own checks (glitches, audio). Returns check.json "draft"."""
    edit = Path(edit).resolve()
    skips = dict(skips or {})
    bad = set(skips) - set(CHECKS)
    if bad:
        raise ValueError(f"no check named {', '.join(sorted(bad))}: the checks are {', '.join(CHECKS)}")
    plan_path = edit / plan_name
    video = Path(video).resolve() if video else None
    src, data = draft_source(edit, plan_path, video, scene) if items else (None, None)
    try:
        from ai_editor import taste as taste_mod
        taste = taste_mod.load_json(edit, count=False)
    except Exception:   # outside the plugin, or no taste yet
        taste = {}
    face = jload(edit / "face.json")
    m = probe(video) if video else {}
    v0 = next((s for s in m.get("streams") or [] if s.get("codec_type") == "video"), {})
    W, H = (data or {}).get("width") or v0.get("width") or 1080, (data or {}).get("height") or v0.get("height") or 1920
    fps = (data or {}).get("fps") or (lambda a, b=1: round(float(a) / float(b), 3))(*str(v0.get("r_frame_rate") or "30").split("/"))
    dur = float((m.get("format") or {}).get("duration") or 0) or (
        (data["durationInFrames"] / data["fps"]) if src == "plan" else float((data or {}).get("duration") or 0))
    items = (from_plan(data, W, H) if src == "plan" else from_scene(data)) if data else []
    plan = data if src == "plan" else None
    res = {}

    def put(name, fn):
        if name in skips:
            res[name] = {"ok": None, "skipped": skips[name], "findings": []}
            return
        got = fn()
        f, note = got if isinstance(got, tuple) else (got, None)
        res[name] = {"ok": not f, "findings": f, **({"note": note} if note else {})}

    none = lambda why: ([], why)  # noqa: E731
    put("safe_zone", lambda: check_safe(items, W, H) if data else none("no plan.json or scene.json"))
    put("face", lambda: check_face(items, face, plan, W, H) if data else none("no plan.json or scene.json"))
    put("glitches", lambda: check_glitches(video, edit, data, items, fps) if video else none("no render (a scene round)"))
    put("audio", lambda: check_audio(video, fps, taste) if video else none("no render (a scene round)"))
    put("repeated_image", lambda: check_repeats(items, edit))
    put("text_size", lambda: check_text(items, taste, W, H))
    put("rules", lambda: check_rules(src, data, items, taste, edit, video, plan_path, dur, W, H) if data else none("no plan.json or scene.json"))
    passed = sum(1 for r in res.values() if r["ok"])
    failed = [k for k, r in res.items() if r["ok"] is False]
    line = f"{passed} of {len(CHECKS)} checks passed" + (f"; failed: {', '.join(failed)}" if failed else "") + (
        f"; skipped: {', '.join(skips)}" if skips else "")
    if write and video:
        sdir = edit / "check"
        sdir.mkdir(exist_ok=True)
        for old in sdir.glob("*.jpg"):
            old.unlink()
        for k, r in res.items():
            for i, f in enumerate(r["findings"][:STILLS_PER_CHECK]):
                p = sdir / f"{k}-{i + 1}.jpg"
                if still(video, {**f, "t": f["t"] if f["t"] is not None else dur / 2}, p):
                    f["still"] = str(p.relative_to(edit))
    doc = {"video": str(video) if video else None, "source": src, "at": time.strftime("%Y-%m-%dT%H:%M:%S"), "line": line,
           "failed": failed, "skipped": [{"name": k, "why": v} for k, v in skips.items()], "checks": res}
    if write:
        out = edit / "check.json"
        whole = jload(out) or {}
        whole["draft"] = doc
        out.write_text(json.dumps(whole, indent=1), encoding="utf-8")
    return doc


def print_doc(doc):
    for k, r in doc["checks"].items():
        state = "SKIP" if r["ok"] is None else "PASS" if r["ok"] else "FAIL"
        print(f"{state} {k}" + (f": {r['skipped']}" if r.get("skipped") else f" ({r['note']})" if r.get("note") else ""))
        for f in r["findings"]:
            at = "" if f["t"] is None else f"{f['t']:.2f} s  "
            print(f"     {at}{f['what']}\n       fix: {f['fix']}" +
                  (f"\n       still: {f['still']}" if f.get("still") else ""))
    print(doc["line"])


# ---------------------------------------------------------------- demo

def demo():
    import tempfile
    # pure parts
    W, H = 1080, 1920
    assert safe_rect(W, H) == SAFE_916 and safe_rect(1920, 1080) == (96, 54, 1824, 1026)
    ok = {"kind": "text", "name": "t", "start": 0, "end": 1, "box": (100, 200, 900, 300)}
    low = {**ok, "box": (100, 1600, 900, 1700)}
    assert not check_safe([ok], W, H) and len(check_safe([low], W, H)) == 1
    assert not check_safe([{**low, "full": True}], W, H)
    tb = text_box({"text": "Comment post", "size": 80, "w": 980, "x": 540, "y": 400})
    assert 900 > tb[2] - tb[0] > 400 and 80 < tb[3] - tb[1] < 100, tb
    face = {"step_s": 0.5, "heads": [{"t": 0, "box": [40, 20, 20, 15]}, {"t": 0.5, "box": [40, 20, 20, 15]}]}   # y 384-672
    on = {**ok, "box": (400, 300, 700, 500)}
    chin = {**ok, "box": (400, 680, 700, 800)}
    assert len(check_face([on], face, None, W, H)[0]) == 1 and not check_face([chin], face, None, W, H)[0]
    assert check_face([on], None, None, W, H)[1]
    flat, grey = bytes([90] * 2304), bytes([128] * 2304)
    moving = [bytes([(i * 7 + k) % 200 for k in range(2304)]) for i in range(30)]
    blk = moving[:10] + [bytes(2304)] + moving[11:]
    assert frame_faults(blk, moving)["black"] == [(10, 1)]
    fl = moving[:5] + [moving[5], grey, moving[5]] + moving[8:]
    assert 6 in frame_faults(fl, [moving[5]] * 30)["flash"]
    fr = moving[:10] + [moving[10]] * 5 + moving[15:]
    assert frame_faults(fr, moving)["freeze"] == [(11, 4)]
    assert frame_faults(fr, moving, hidden=set(range(30)))["freeze"] == []
    inset = [bytes([90] * 2000 + [(i * 37) % 255] * 304) for i in range(30)]   # a still graphic, a moving corner
    assert frame_faults([inset[0]] * 30, moving, fine=inset)["freeze"] == []
    assert frame_faults([flat] * 10, None)["freeze"] == []
    cap = {"kind": "caption", "name": "captions", "start": 0, "end": 5, "box": (100, 1300, 980, 1400), "style": {"size_pct": 3.0}}
    assert len(check_text([cap], {"captions": {"size_pct": 3.6}}, W, H)) == 1
    assert not check_text([{**cap, "style": {"size_pct": 3.6}}], {"captions": {"size_pct": 3.6}}, W, H)
    assert len(check_text([{**ok, "size": 30}], {}, W, H)) == 1
    assert len(check_rules("plan", {"zooms": [{"scale": 1.2, "kind": "push"}] * 3}, [cap], {"zoom": {"per_min": 0, "kind": "push"},
               "captions": {"size_pct": 3.6, "y_pct": 60}}, Path("/nonexistent"), None, Path("/nonexistent/plan.json"), 30, W, H)) == 1
    assert not check_rules("plan", {"zooms": [{"scale": 1.2, "kind": "push"}] * 2}, [], {"zoom": {"per_min": 4, "kind": "push"}},
                           Path("/nonexistent"), None, Path("/nonexistent/plan.json"), 30, W, H)
    # a real clip: one bad draft (black frame, two audio streams, a repeated picture, small captions), one good draft
    with tempfile.TemporaryDirectory() as td:
        e = Path(td) / "edits" / "demo"
        (e / "images").mkdir(parents=True)
        os.environ["AI_EDITOR_HOME"] = str(Path(td) / "home")
        Path(td, "home").mkdir()
        Path(td, "home", "taste.json").write_text(json.dumps({"captions": {"size_pct": 3.6}, "sound": {"lufs": -14}}), encoding="utf-8")
        ff = lambda *a: subprocess.run(["ffmpeg", "-v", "error", "-y", *a], check=True)  # noqa: E731
        ff("-f", "lavfi", "-i", "testsrc2=s=270x480:r=30:d=3", "-f", "lavfi", "-i", "sine=f=440:d=3", "-af", "volume=7.7dB",
           "-pix_fmt", "yuv420p", "-shortest", str(e / "cut.mp4"))
        ff("-f", "lavfi", "-i", "testsrc=s=200x200:d=1", "-frames:v", "1", str(e / "images" / "a.png"))
        ff("-i", str(e / "images" / "a.png"), "-vf", "scale=180:180", str(e / "images" / "b.png"))
        ff("-f", "lavfi", "-i", "mandelbrot=s=200x200", "-frames:v", "1", str(e / "images" / "c.png"))
        plan = {"video": "cut.mp4", "width": 270, "height": 480, "fps": 30, "durationInFrames": 90, "zooms": [], "texts": [],
                "captions": {"style": {"size_pct": 3.6, "y_pct": 70}, "chunks": [{"start": 0, "end": 3, "text": "hi", "words": []}]},
                "cards": [{"trigger_word": "a", "src": "images/a.png", "format": "plain", "box": [20, 20, 60, 20], "start": 0.2, "end": 0.8},
                          {"trigger_word": "c", "src": "images/c.png", "format": "plain", "box": [20, 20, 60, 20], "start": 1.2, "end": 1.8}]}
        good = e / "render.mp4"
        ff("-i", str(e / "cut.mp4"), "-c", "copy", str(good))
        (e / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
        doc = run(e, good)
        assert doc["failed"] == [] and doc["line"] == "7 of 7 checks passed", json.dumps(doc, indent=1)
        bad = e / "bad.mp4"
        ff("-i", str(e / "cut.mp4"), "-f", "lavfi", "-i", "sine=f=220:d=3", "-filter_complex",
           "[0:v]drawbox=enable='eq(n,45)':x=0:y=0:w=iw:h=ih:color=black:t=fill[v]", "-map", "[v]", "-map", "0:a", "-map", "1:a",
           "-pix_fmt", "yuv420p", str(bad))
        plan["cards"][1]["src"] = "images/b.png"   # a near copy of a.png
        plan["captions"]["style"]["size_pct"] = 3.0
        (e / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
        doc = run(e, bad)
        assert set(doc["failed"]) == {"glitches", "audio", "repeated_image", "text_size"}, doc["failed"]
        assert doc["checks"]["glitches"]["findings"][0]["t"] == 1.5, doc["checks"]["glitches"]
        assert (e / doc["checks"]["repeated_image"]["findings"][0]["still"]).is_file()
        assert json.loads((e / "check.json").read_text(encoding="utf-8"))["draft"]["line"].startswith("3 of 7")
        doc = run(e, bad, skips={k: "demo" for k in ("glitches", "audio", "repeated_image", "text_size")})
        assert doc["failed"] == [] and doc["line"].startswith("3 of 7") and "skipped" in doc["line"]
        try:
            run(e, bad, skips={"nope": "x"})
            raise AssertionError("an unknown check name must be refused")
        except ValueError:
            pass
    print("demo ok")


def main():
    if sys.argv[1:] == ["demo"]:
        return demo()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["run"])
    ap.add_argument("edit")
    ap.add_argument("--video", help="the draft (default: render.mp4 for plan.json)")
    ap.add_argument("--plan", default="plan.json")
    ap.add_argument("--scene", action="store_true", help="read scene.json even when the video is the plan's render")
    ap.add_argument("--skip-check", action="append", default=[], metavar="NAME", choices=CHECKS)
    ap.add_argument("--why", action="append", default=[], metavar="REASON", help="one per --skip-check, in order")
    a = ap.parse_args()
    if len(a.why) != len(a.skip_check) or any(not w.strip() for w in a.why):
        sys.exit("every --skip-check needs its own --why \"<reason>\"")
    edit = Path(a.edit)
    video = a.video or edit / ("render" + Path(a.plan).stem[len("plan"):] + ".mp4")
    doc = run(edit, video if Path(video).is_file() else None, a.plan, dict(zip(a.skip_check, a.why)), a.scene)
    print_doc(doc)
    print(edit.resolve() / "check.json")
    sys.exit(1 if doc["failed"] else 0)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""The copy check: how close each part of a draft is to the reference reels it copies, before the user sees the stills.

    python3 copycheck.py check <edit> [--root DIR]   <edit>/check.json "copy" (beside gate.py's "draft"): a match score (0-100) for each part (cut,
                                  captions, title, layout, visuals, sound) and the gap in words ("caption size
                                  4.2 vs ref 3.1, too big"). Prints one line a part. Exit 1 when a part is under the bar.
    python3 copycheck.py fix <edit> [--root DIR]     writes the reference's value for every failing setting into
                                  <edit>/style.json (plan.py reads it) and prints what changed; a cut gap is printed
                                  for the cut skill (it needs a new cut). Then plan.py, edit.py stills and check again.
    python3 copycheck.py demo                        self-check

Ours comes from the plan (plan.json, the cut's words.json and spans.json), so the check runs at the stills, before any
render. Theirs is the median of the measures of the edit's reference reels (<library>/custom/references/<id>/
measured.json, references.py; the features and tolerances are creator-teardown's match.py, the same ones it uses on a
render). A part scores the share of its measured features that pass. BAR is the pass mark; at most ROUNDS fix rounds.
Each part also gets a pair of stills for the review page: the draft's and the reference's at the same point.
Stdlib only (ffmpeg for the stills).
"""
import json
import statistics
import subprocess
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import recipes  # noqa: E402
import references  # noqa: E402

MATCH = Path(__file__).resolve().parents[3] / "creator-teardown" / "skills" / "creator-teardown" / "scripts"
sys.path.insert(0, str(MATCH))
import match  # noqa: E402

BAR = 90   # a part with one feature off in ten still passes; two do not
ROUNDS = 2
OUT = "check.json"   # gate.py's file: the copy check is its "copy" key, its line joins the gate's on the round
PART_OF = {"shots_per_min": "cut", "longest_hold_s": "cut", "wpm": "cut",
           "captions": "captions", "words_per_line": "captions", "size_pct": "captions", "font": "captions",
           "weight": "captions", "case": "captions", "color": "captions", "box": "captions", "y_pct": "captions",
           "highlight": "captions", "stack_pct": "captions", "accent_pct": "captions", "accent_keyword_pct": "captions",
           "light_pct": "captions", "light_face": "captions", "big_ratio": "captions",
           "title_open": "title", "cap_side": "layout", "safe_pct": "layout", "broll_pct": "layout",
           "card_pct": "visuals", "card_kind": "visuals", "zooms_per_min": "visuals", "zoom_scale": "visuals",
           "luma": "visuals", "sat": "visuals", "music": "sound", "sfx_per_min": "sound"}
# a failing feature -> the style.json setting plan.py reads, and how to turn the reference's value into it
FIX = {"captions": ("captions.present", bool), "size_pct": ("captions.size_pct", float), "y_pct": ("captions.y_pct", float), "weight": ("captions.weight", int),
       "case": ("captions.case", str), "color": ("captions.color", str), "box": ("captions.box", bool),
       "words_per_line": ("captions.words_per_caption", lambda v: max(1, round(v))),
       "font": ("captions.font_match", str), "highlight": ("captions.highlight_color", lambda v: None if v == "none" else v),
       "zooms_per_min": ("zoom.per_min", float), "zoom_scale": ("zoom.scale", float),
       "sfx_per_min": ("sound.sfx_per_min", float), "music": ("sound.music.present_pct", lambda v: 100 if v else 0),
       "card_pct": ("graphics.share_pct", float)}
WORDS = {"size_pct": ("too big", "too small"), "y_pct": ("too low", "too high"), "weight": ("too heavy", "too light"),
         "words_per_line": ("too many words", "too few words"), "zooms_per_min": ("too many", "too few"),
         "zoom_scale": ("too big", "too small"), "sfx_per_min": ("too many", "too few"), "card_pct": ("too much", "too little"),
         "safe_pct": ("more inside the safe zone", "less inside the safe zone"), "shots_per_min": ("too fast", "too slow"), "wpm": ("too fast", "too slow"), "longest_hold_s": ("too long", "too short")}
CARD_KIND = {"logo": "logo", "logo_cluster": "logo", "capture": "real screenshot", "browser": "real screenshot",
             "post": "real screenshot", "terminal": "real screenshot", "chat": "real screenshot", "image": "photo",
             "photo": "photo", "video": "b-roll", "video_card": "b-roll"}


def _load(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def ours(edit):
    """The draft's features from its plan (the same names as match.py's rows)."""
    edit = Path(edit)
    p = _load(edit / "plan.json") or {}
    fps = p.get("fps") or 30
    dur = (p.get("durationInFrames") or 0) / fps
    if not dur:
        raise ValueError(f"no plan.json with a duration in {edit}")
    cap = p.get("captions") or {}
    st = cap.get("style") or {}
    on = bool(st.get("present", bool(cap.get("chunks"))))
    chunks = cap.get("chunks") or []
    wpl = statistics.median(len(c.get("words") or str(c.get("text", "")).split()) for c in chunks) if chunks else st.get("words_per_caption")
    cards = p.get("cards") or []
    # visual.py sees punches, not slow pushes: count the zooms it would see (not a push, or 1.15x and up)
    zs = [z for z in p.get("zooms") or [] if z.get("kind") != "push" or (z.get("scale") or 1) >= 1.15]
    kinds = Counter()
    for c in cards:
        kinds[CARD_KIND.get(((c.get("anim") or {}).get("type") or ""), "text card")] += (c.get("end") or 0) - (c.get("start") or 0)
    words = _load(edit / "words.json")
    words = words.get("words", words) if isinstance(words, dict) else words or []
    spans = _load(edit / "spans.json")
    spans = spans.get("spans", spans) if isinstance(spans, dict) else spans
    tall = (p.get("height") or 16) >= (p.get("width") or 9)
    l, t, r, b = match.SAFE if tall else match.SAFE_WIDE
    boxes = [c["box"] for c in cards if isinstance(c.get("box"), list) and len(c["box"]) == 4 and c["box"][2] * c["box"][3] < 6000]
    if on and st.get("y_pct"):   # the caption line: its width and height around its centre
        w, h = st.get("width_pct") or 70, (st.get("size_pct") or 4) * 1.3
        boxes.append([50 - w / 2, st["y_pct"] - h / 2, w, h])
    safe = round(100 * sum(x >= l - 1 and y >= t - 1 and x + w <= 101 - r and y + h <= 101 - b for x, y, w, h in boxes) / len(boxes)) if boxes else None
    o = {"captions": on, "safe_pct": safe,
         "size_pct": st.get("size_pct") if on else None, "y_pct": st.get("y_pct") if on else None,
         "weight": st.get("weight") if on else None,
         "case": {"as_is": "sentence"}.get(st.get("case"), st.get("case")) if on else None,   # as said reads as sentence case
         "color": st.get("color") if on else None, "box": bool(st.get("box")) if on else None,
         "words_per_line": round(wpl, 1) if on and wpl else None, "font": st.get("font_match") if on else None,
         "highlight": (st.get("highlight_color") if st.get("highlight_color") not in (None, st.get("color")) else "none") if on else None,
         "zooms_per_min": round(len(zs) / dur * 60, 1), "zoom_scale": round(statistics.median(z.get("scale") or 1 for z in zs), 2) if zs else None,
         "card_pct": round(100 * min(dur, sum((c.get("end") or 0) - (c.get("start") or 0) for c in cards)) / dur),
         "card_kind": kinds.most_common(1)[0][0] if kinds else "none",
         "sfx_per_min": round(len(p.get("sfx") or []) / dur * 60, 1), "music": bool(p.get("music")),
         "title_open": bool(p.get("title")) or any((x.get("start") or 0) < 3 for x in (p.get("texts") or [])
                                                   + [c for c in cards if c.get("lane") == "title"]),
         "wpm": round(len([w for w in words if w.get("type", "word") == "word"]) / dur * 60) if words else None,
         "shots_per_min": round(len(spans) / dur * 60, 1) if isinstance(spans, list) and spans else None}
    return o


def theirs(root, rec):
    """The reference side: match.side() over the measured reference reels of the edit's recipe, or None."""
    rows = [m for r in references.for_recipe(root, rec) for m in [_load(Path(r["dir"]) / "measured.json")] if isinstance(m, dict)]
    if not rows:
        return None, []
    full = [{**{k: None for k in PART_OF}, "kinds": {}, **m} for m in rows]
    c = match.side(full)
    c["font"] = ((rec.get("parts") or {}).get("captions") or {}).get("settings", {}).get("captions.font_match")
    return c, references.for_recipe(root, rec)


def gap_words(k, label, a, b):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and k in WORDS:
        w = WORDS[k][0] if b > a else WORDS[k][1]
        return f"{label} {b} vs ref {a}, {w}"
    w = lambda v: "none" if v is None else "yes" if v is True else "no" if v is False else v
    return f"{label}: {w(b)} vs ref {w(a)}, different"


def score(c, o):
    """{part: {"score", "gaps": [words], "fails": [feature], "n"}} for the six parts."""
    out = {p: {"score": None, "gaps": [], "fails": [], "n": 0} for p in recipes.PARTS}
    passed = Counter()
    for k, label, a, b, res in match.compare(c, o):
        p = PART_OF.get(k)
        if not p or res == "n/a":
            continue
        out[p]["n"] += 1
        if res == "pass":
            passed[p] += 1
        else:
            out[p]["fails"].append(k)
            out[p]["gaps"].append(gap_words(k, label, a, b))
    for p, v in out.items():
        if v["n"]:
            v["score"] = round(100 * passed[p] / v["n"])
    return out


def _stills(edit, refs, n=len(recipes.PARTS)):
    """A draft still and a reference still at the same point, one pair a part: stills/copy/<part>-draft|ref.jpg."""
    d = Path(edit) / "stills"
    mine = sorted(x for x in d.glob("*.png")) if d.is_dir() else []
    frames = sorted((Path(refs[0]["dir"]) / "frames").glob("*.jpg")) if refs else []
    if not mine or not frames:
        return {}
    (d / "copy").mkdir(exist_ok=True)
    out = {}
    for i, p in enumerate(recipes.PARTS):
        pos = (i + 0.5) / n
        a, b = mine[min(len(mine) - 1, int(pos * len(mine)))], frames[min(len(frames) - 1, int(pos * len(frames)))]
        da, db = d / "copy" / f"{p}-draft.jpg", d / "copy" / f"{p}-ref.jpg"
        for src, dst in ((a, da), (b, db)):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vf", "scale=-2:360", str(dst)], capture_output=True)
        if da.is_file() and db.is_file():
            out[p] = {"draft": str(da.relative_to(edit)), "ref": str(db.relative_to(edit))}
    return out


def check(root, edit):
    """Score the draft against its recipe's references and write it into <edit>/check.json "copy". Returns the dict."""
    rec = recipes.of_edit(edit)
    if not rec:
        raise ValueError("this edit has no recipe.json (recipes.py use)")
    c, refs = theirs(root, rec)
    if c is None:
        raise ValueError("no measured reference reels for this recipe (references.py from-teardown or measure)")
    o = ours(edit)
    sc = score(c, o)
    whole = _load(Path(edit) / OUT) or {}
    prev = whole.get("copy") or {}
    pairs = _stills(edit, refs)
    res = {"recipe": rec["id"], "refs": [r["id"] for r in refs], "bar": BAR, "round": (prev.get("round") or 0) + 1,
           "parts": [{"part": p, "name": recipes.PART_NAMES[p], **sc[p], **({"stills": pairs[p]} if p in pairs else {}),
                      "ok": sc[p]["score"] is None or sc[p]["score"] >= BAR} for p in recipes.PARTS],
           "theirs": c, "ours": o, "approved": prev.get("approved") or []}
    sc_ = [p for p in res["parts"] if p["score"] is not None]
    res["line"] = (f"copy check {sum(p['ok'] for p in sc_)} of {len(sc_)} parts match the reference: "
                   + ", ".join(f"{p['name'].lower()} {p['score']}%" for p in sc_))
    whole["copy"] = res
    (Path(edit) / OUT).write_text(json.dumps(whole, indent=1, default=str), encoding="utf-8")
    return res


def fix(edit):
    """The reference's value for each failing setting into <edit>/style.json. Returns (changes, needs the cut)."""
    res = (_load(Path(edit) / OUT) or {}).get("copy")
    if not res:
        raise ValueError("run check first")
    sp = Path(edit) / "style.json"
    style = _load(sp) or {}
    changed, cut = [], []
    for part in res["parts"]:
        for k in part["fails"]:
            v = res["theirs"].get(k)
            if k in FIX and v is not None:
                key, conv = FIX[k]
                val = conv(v)
                cur = style
                *head, last = key.split(".")
                for h in head:
                    cur = cur.setdefault(h, {}) if isinstance(cur.get(h), dict) or h not in cur else cur[h]
                cur[last] = val
                changed.append(f"{key} = {json.dumps(val)}")
            elif part["part"] == "cut":
                cut.append(gap_words(k, k, v, res["ours"].get(k)))
    sp.write_text(json.dumps(style, indent=1), encoding="utf-8")
    return changed, cut


def demo():
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        ed = root / "edits" / "a"
        (ed / "stills").mkdir(parents=True)
        (ed / "recipe.json").write_text(json.dumps({"id": "just-talking", "types": ["reel"], "parts": {
            "captions": {"settings": {"captions.font_match": "TikTok Sans"}}}}), encoding="utf-8")
        plan = {"fps": 30, "durationInFrames": 1800, "captions": {"style": {"present": True, "size_pct": 4.2, "y_pct": 66,
                "weight": 600, "case": "as_is", "color": "#FFFFFF", "font_match": "TikTok Sans"},
                "chunks": [{"text": "one two three", "words": [{}, {}, {}]}] * 3},
                "zooms": [{"scale": 1.18}] * 3, "cards": [{"start": 1, "end": 7, "anim": {"type": "capture"}}], "sfx": [{}] * 2}
        (ed / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
        (ed / "words.json").write_text(json.dumps([{"text": "w"}] * 170), encoding="utf-8")
        (ed / "style.json").write_text(json.dumps({"captions": {"size_pct": 4.2}}), encoding="utf-8")
        o = ours(ed)
        assert ours(ed)["zooms_per_min"] == 3.0
        plan["zooms"] += [{"scale": 1.08, "kind": "push"}] * 4   # slow pushes: not counted
        (ed / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
        o = ours(ed)
        plan["zooms"] = plan["zooms"][:3]
        (ed / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
        assert o["words_per_line"] == 3 and o["zooms_per_min"] == 3.0 and o["card_pct"] == 10 and o["card_kind"] == "real screenshot"
        assert o["wpm"] == 170 and o["sfx_per_min"] == 2.0 and o["shots_per_min"] is None
        try:
            check(root, ed)
            raise AssertionError("no references")
        except ValueError:
            pass
        # one measured reference reel linked to the reel type: smaller captions, higher, one word, more zooms
        rd = references.ref_dir(root) / "r1"
        (rd / "frames").mkdir(parents=True)
        (rd / "reference.json").write_text(json.dumps({"recipes": ["reel"], "copy": "one word captions"}), encoding="utf-8")
        (rd / "measured.json").write_text(json.dumps({"captions": True, "size_pct": 3.1, "y_pct": 72.0, "weight": 600,
                                                      "case": "as_is", "color": "#FFFFFF", "box": False, "words_per_line": 1.0,
                                                      "highlight": "none", "zooms_per_min": 6.0, "zoom_scale": 1.18,
                                                      "card_pct": 12, "card_kind": "real screenshot", "kinds": {"real screenshot": 12},
                                                      "wpm": 175, "sfx_per_min": 2.5, "music": False}), encoding="utf-8")
        for i in range(4):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=gray:s=90x160", "-frames:v", "1",
                            str(rd / "frames" / f"{i:04d}.jpg")], check=True)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=white:s=90x160", "-frames:v", "1",
                            str(ed / "stills" / f"{i:02d}.png")], check=True)
        res = check(root, ed)
        cap = next(p for p in res["parts"] if p["part"] == "captions")
        assert cap["score"] < BAR and not cap["ok"] and "caption size (% of height) 4.2 vs ref 3.1, too big" in cap["gaps"], cap
        assert "caption words a line 3 vs ref 1.0, too many words" in cap["gaps"], cap["gaps"]
        vis = next(p for p in res["parts"] if p["part"] == "visuals")
        assert "zooms a minute 3.0 vs ref 6.0, too few" in vis["gaps"], vis
        snd = next(p for p in res["parts"] if p["part"] == "sound")
        assert snd["score"] == 100 and snd["ok"], snd
        assert (ed / cap["stills"]["draft"]).is_file() and (ed / cap["stills"]["ref"]).is_file()
        # fix: the reference's values go into the edit's style.json; then the plan (here: by hand) and a second round
        changed, cut = fix(ed)
        st = json.loads((ed / "style.json").read_text(encoding="utf-8"))
        assert st["captions"]["size_pct"] == 3.1 and st["captions"]["words_per_caption"] == 1 and st["zoom"]["per_min"] == 6.0, st
        assert "captions.size_pct = 3.1" in changed and cut == []
        plan["captions"]["style"].update(size_pct=3.1, y_pct=72.0)
        plan["captions"]["chunks"] = [{"words": [{}]}] * 9
        plan["zooms"] = [{"scale": 1.18}] * 6
        (ed / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
        res = check(root, ed)
        assert res["round"] == 2 and all(p["ok"] for p in res["parts"]), [(p["part"], p["score"], p["gaps"]) for p in res["parts"]]
        whole = json.loads((ed / OUT).read_text(encoding="utf-8"))
        assert whole["copy"]["line"].startswith("copy check 4 of 4 parts match the reference: cut 100%, captions 90%"), whole["copy"]["line"]
    print("copycheck demo ok")


def main():
    a = sys.argv[1:]
    flag = lambda k: a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else None
    root = recipes._lib(flag("--root"))
    if a[:1] == ["demo"]:
        return demo()
    try:
        if a[:1] == ["check"] and len(a) >= 2:
            res = check(root, a[1])
            for p in res["parts"]:
                s = "-" if p["score"] is None else f"{p['score']}%"
                print(f"{p['name']:9} {s:>5}  {'ok' if p['ok'] else 'UNDER ' + str(BAR)}  {'; '.join(p['gaps'])}")
            print(f"{res['line']}. Round {res['round']} of {ROUNDS} against {', '.join(res['refs'])} -> {Path(a[1]) / OUT} (copy)")
            sys.exit(0 if all(p["ok"] for p in res["parts"]) else 1)
        elif a[:1] == ["fix"] and len(a) >= 2:
            changed, cut = fix(a[1])
            print("\n".join(["style.json: " + c for c in changed] + ["cut: " + c for c in cut]) or "nothing to fix")
        else:
            print(__doc__)
            sys.exit(2)
    except ValueError as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()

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
render). Each feature scores 1 inside its tolerance, falling in a straight line to 0 at 3 times the tolerance (a yes/no
feature: 1 or 0); a part scores the average of its features. The safe zone is gate.py's hard rule, never a copy score;
layout compares where the face sits, where the cards go and where the captions sit against the face.
The user's own taste wins: a gap whose setting a live taste rule or taste.json sets for this edit (taste.load_json, the
rules scoped to it) is "kept your rule", costs no points and is never fixed. A word rule counts when it says no, never or
less about the feature ("No quick zoom in then zoom out" keeps the zooms).
BAR is the pass mark; at most ROUNDS fix rounds.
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
sys.path.insert(1, str(Path(__file__).resolve().parent.parent))
import recipes  # noqa: E402
import references  # noqa: E402

MATCH = Path(__file__).resolve().parents[3] / "creator-teardown" / "skills" / "creator-teardown" / "scripts"
sys.path.insert(0, str(MATCH))
import match  # noqa: E402

BAR = 90     # a part's average; a small gap on one feature in ten still passes
FLOOR = 0.75  # and no feature past 1.5 times its tolerance (one-word captions copied as three is never "close enough")
ROUNDS = 2
OUT = "check.json"   # gate.py's file: the copy check is its "copy" key, its line joins the gate's on the round
# feature: (part, label, rel, abs) for a number (tolerance = max(abs, rel x the reference)), or (part, label, test) for the rest
FEATS = {
    "shots_per_min": ("cut", "cut rate (shots a minute)", 0.35, 2), "longest_hold_s": ("cut", "longest hold (s)", 0.4, 2),
    "wpm": ("cut", "pace after the cut (words a minute)", 0.12, 10),
    "captions": ("captions", "captions burned in", lambda c, o: c == o),
    "words_per_line": ("captions", "caption words a line", 0, 1), "size_pct": ("captions", "caption size (% of height)", 0.2, 0.5),
    "font": ("captions", "caption font", lambda c, o: str(c).lower() == str(o).lower()),
    "weight": ("captions", "caption weight", 0, 100), "case": ("captions", "caption case", lambda c, o: c == o),
    "color": ("captions", "caption colour", lambda c, o: match._le(match.cdist(c, o), 60)),
    "box": ("captions", "caption box", lambda c, o: c == o), "y_pct": ("captions", "caption height (% down)", 0, 6),
    "highlight": ("captions", "caption highlight colour", lambda c, o: c == o == "none" or match._le(match.cdist(c, o), 60)),
    "stack_pct": ("captions", "caption pages on 2+ lines (%)", 0, 15), "big_ratio": ("captions", "big keyword size (x)", 0.25, 0.2),
    "title_open": ("title", "title at the open", lambda c, o: c == o),
    "face_y_pct": ("layout", "face height (% down)", 0, 8), "card_y_pct": ("layout", "where cards sit (% down)", 0, 12),
    "cap_side": ("layout", "captions against the face", lambda c, o: c == o), "broll_pct": ("layout", "b-roll (speaker off screen, %)", 0.3, 10),
    "card_pct": ("visuals", "card time (%)", 0.3, 10), "card_kind": ("visuals", "main card kind", None),
    "zooms_per_min": ("visuals", "zooms a minute", 0.4, 1.5), "zoom_scale": ("visuals", "zoom size (x)", 0.1, 0.06),
    "music": ("sound", "music bed", lambda c, o: bool(c) == bool(o)), "sfx_per_min": ("sound", "sound effects a minute", 0.5, 2),
}
PART_OF = {k: v[0] for k, v in FEATS.items()}
# a gap -> the style.json setting plan.py reads, and how to turn the reference's value into it
FIX = {"captions": ("captions.present", bool), "size_pct": ("captions.size_pct", float), "y_pct": ("captions.y_pct", float),
       "weight": ("captions.weight", int), "case": ("captions.case", str), "color": ("captions.color", str), "box": ("captions.box", bool),
       "words_per_line": ("captions.words_per_caption", lambda v: max(1, round(v))),
       "font": ("captions.font_match", str), "highlight": ("captions.highlight_color", lambda v: None if v == "none" else v),
       "zooms_per_min": ("zoom.per_min", float), "zoom_scale": ("zoom.scale", float),
       "sfx_per_min": ("sound.sfx_per_min", float), "music": ("sound.music.present_pct", lambda v: 100 if v else 0),
       "card_pct": ("graphics.share_pct", float)}
# a word rule about a feature: its words, said with no / never / less (so the rule is against more of it)
RULE_WORDS = {"zooms_per_min": "zooms?", "zoom_scale": "zooms?", "music": "music", "sfx_per_min": "sound effects"}
# (whole words, and no card words: Max's "not loose cards" and "no white card behind" are about what a card is, not how much)
WORDS = {"size_pct": ("too big", "too small"), "y_pct": ("too low", "too high"), "weight": ("too heavy", "too light"),
         "words_per_line": ("too many words", "too few words"), "zooms_per_min": ("too many", "too few"),
         "zoom_scale": ("too big", "too small"), "sfx_per_min": ("too many", "too few"), "card_pct": ("too much", "too little"),
         "face_y_pct": ("too low", "too high"), "card_y_pct": ("too low", "too high"), "broll_pct": ("too much", "too little"),
         "shots_per_min": ("too fast", "too slow"), "wpm": ("too fast", "too slow"), "longest_hold_s": ("too long", "too short")}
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
    heads = [h["box"] for h in (_load(edit / "face.json") or {}).get("heads") or [] if isinstance(h.get("box"), list)]
    face = statistics.median(b[1] + b[3] / 2 for b in heads) if heads else None
    top, bottom = (statistics.median(b[1] for b in heads), statistics.median(b[1] + b[3] for b in heads)) if heads else (None, None)
    boxes = [c["box"] for c in cards if isinstance(c.get("box"), list) and len(c["box"]) == 4]
    side = None
    if on and st.get("y_pct") and heads:
        side = "above" if st["y_pct"] < top else "below" if st["y_pct"] > bottom else "on"
    o = {"captions": on, "face_y_pct": round(face, 1) if face is not None else None, "cap_side": side,
         "card_y_pct": round(statistics.median(b[1] + b[3] / 2 for b in boxes), 1) if boxes else None,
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
    seed = set(PART_OF) | {"light_face", "light_pct", "accent_pct", "accent_keyword_pct", "safe_pct", "luma", "sat", "big_ratio",
                           "stack_pct", "highlight", "title_open"}   # every key match.side() reads
    full = [{**{k: None for k in seed}, "kinds": {}, **m} for m in rows]
    c = match.side(full)
    c["font"] = ((rec.get("parts") or {}).get("captions") or {}).get("settings", {}).get("captions.font_match")
    return c, references.for_recipe(root, rec)


def gap_words(k, label, a, b):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and k in WORDS:
        w = WORDS[k][0] if b > a else WORDS[k][1]
        return f"{label} {b} vs ref {a}, {w}"
    w = lambda v: "none" if v is None else "yes" if v is True else "no" if v is False else v
    return f"{label}: {w(b)} vs ref {w(a)}, different"


def grade(k, c, o, kinds=None):
    """1 inside the feature's tolerance, down in a straight line to 0 at 3 times it; 1 or 0 for a yes/no feature."""
    f = FEATS[k]
    if k == "card_kind":
        return float(o == c or (kinds or {}).get(o, 0) >= 20)
    if callable(f[2]):
        return float(bool(f[2](c, o)))
    tol = max(f[3], f[2] * abs(c))
    d = abs(o - c)
    return 1.0 if d <= tol else max(0.0, 1 - (d - tol) / (2 * tol)) if tol else 0.0


def score(c, o, kept=None):
    """{part: {"score", "gaps": [words], "fails": [feature], "kept": [words], "n"}}. A kept feature (the user's rule
    against the reference) costs nothing and is never a gap."""
    kept = kept or {}
    out = {p: {"score": None, "gaps": [], "fails": [], "kept": [], "n": 0, "low": 1.0} for p in recipes.PARTS}
    got = Counter()
    for k, f in FEATS.items():
        a, b = c.get(k), o.get(k)
        if a is None or b is None:
            continue
        p = f[0]
        g = grade(k, a, b, c.get("kinds"))
        if g < 1 and k in kept:
            out[p]["kept"].append(f"kept your rule: {kept[k]}")
            g = 1.0
        out[p]["n"] += 1
        got[p] += g
        out[p]["low"] = min(out[p]["low"], round(g, 2))
        if g < 1:
            out[p]["fails"].append(k)
            out[p]["gaps"].append(gap_words(k, f[1], a, b))
    for p, v in out.items():
        if v["n"]:
            v["score"] = round(100 * got[p] / v["n"])
    return out


def kept_rules(edit, c, o):
    """{feature: the user's words} for each gap the user's own taste decides for this edit: a live rule (every video,
    this video, this style or this recipe) whose setting is the feature's, or that says no / never / less about it, or a
    taste.json value the reference would change."""
    import re
    try:
        from ai_editor import taste
        data = taste.load_json(edit, count=False)
        name = Path(edit).resolve().name
        sc, _ = taste.style_scope(Path(edit))
        scopes = {"all", f"video:{name}", sc, *taste.recipe_scopes(edit)} - {None}
        rules = [r for r in taste.load_rules() if not r.get("off") and r.get("scope") in scopes] if taste.rules_path().exists() else []
    except Exception:   # noqa: BLE001  no taste yet, or an unreadable file: nothing kept
        return {}
    out = {}
    for k in FEATS:
        a, b = c.get(k), o.get(k)
        if a is None or b is None or grade(k, a, b, c.get("kinds")) >= 1:
            continue
        key = FIX.get(k, (None,))[0]
        r = next((r for r in rules if key and r.get("setting") == key), None)
        if not r and k in RULE_WORDS:
            w = RULE_WORDS[k]
            r = next((r for r in rules if re.search(rf"\b(no|never|not|without|less|fewer|rare)\b[^.:;]{{0,40}}\b{w}\b|\b{w}\b[^.:;]{{0,40}}\b(rare|never|less|fewer)\b",
                                                   r["rule"], re.I)), None)
        if r:
            out[k] = r["rule"]
        elif key and _get(data, key) is not None and FIX[k][1](a) != _get(data, key):
            out[k] = f"{key} = {json.dumps(_get(data, key))} in your settings"
    return out


def _get(d, key):
    for x in key.split("."):
        d = d.get(x) if isinstance(d, dict) else None
    return d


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
    kept = kept_rules(edit, c, o)
    sc = score(c, o, kept)
    whole = _load(Path(edit) / OUT) or {}
    prev = whole.get("copy") or {}
    pairs = _stills(edit, refs)
    res = {"recipe": rec["id"], "refs": [r["id"] for r in refs], "bar": BAR, "round": (prev.get("round") or 0) + 1,
           "parts": [{"part": p, "name": recipes.PART_NAMES[p], **sc[p], **({"stills": pairs[p]} if p in pairs else {}),
                      "ok": sc[p]["score"] is None or (sc[p]["score"] >= BAR and sc[p]["low"] >= FLOOR)} for p in recipes.PARTS],
           "theirs": c, "ours": o, "kept": kept, "approved": prev.get("approved") or []}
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
        (ed / "face.json").write_text(json.dumps({"heads": [{"t": 0, "box": [30, 20, 40, 30]}]}), encoding="utf-8")
        plan["cards"][0]["box"] = [10, 60, 80, 20]
        (ed / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
        from ai_editor import taste   # the user's own rules, in a temp taste folder
        taste.HOME = root / "home"
        taste.HOME.mkdir()
        taste.save_rules([taste.new_rule(1, "Visuals", "No quick zoom in then zoom out: zooms are slow and rare", None, None, "all")])
        o = ours(ed)
        assert ours(ed)["zooms_per_min"] == 3.0
        plan["zooms"] += [{"scale": 1.08, "kind": "push"}] * 4   # slow pushes: not counted
        (ed / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
        o = ours(ed)
        plan["zooms"] = plan["zooms"][:3]
        (ed / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
        assert o["words_per_line"] == 3 and o["zooms_per_min"] == 3.0 and o["card_pct"] == 10 and o["card_kind"] == "real screenshot"
        assert o["wpm"] == 170 and o["sfx_per_min"] == 2.0 and o["shots_per_min"] is None and "safe_pct" not in o
        assert o["face_y_pct"] == 35 and o["card_y_pct"] == 70 and o["cap_side"] == "below"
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
                                                      "case": "sentence", "color": "#FFFFFF", "box": False, "words_per_line": 1.0,
                                                      "face_y_pct": 33.0, "card_y_pct": 40.0, "cap_side": "below",
                                                      "highlight": "none", "zooms_per_min": 6.0, "zoom_scale": 1.18,
                                                      "card_pct": 12, "card_kind": "real screenshot", "kinds": {"real screenshot": 12},
                                                      "wpm": 175, "sfx_per_min": 2.5, "music": False}), encoding="utf-8")
        for i in range(4):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=gray:s=90x160", "-frames:v", "1",
                            str(rd / "frames" / f"{i:04d}.jpg")], check=True)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=white:s=90x160", "-frames:v", "1",
                            str(ed / "stills" / f"{i:02d}.png")], check=True)
        res = check(root, ed)
        P = {p["part"]: p for p in res["parts"]}
        cap = P["captions"]
        # graded: two gaps in ten features is 91%, still under because one-word captions copied as three is far off
        assert cap["score"] == 91 and not cap["ok"] and "caption size (% of height) 4.2 vs ref 3.1, too big" in cap["gaps"], cap
        assert "caption words a line 3 vs ref 1.0, too many words" in cap["gaps"], cap["gaps"]
        # the user's rule against zooms wins over the reference's 6 a minute: no points lost, a line saying so
        vis = P["visuals"]
        assert vis["score"] == 100 and vis["ok"] and vis["kept"] == ["kept your rule: No quick zoom in then zoom out: zooms are slow and rare"], vis
        lay = P["layout"]   # the face sits where theirs does; the cards sit lower; never the safe zone
        assert lay["gaps"] == ["where cards sit (% down) 70.0 vs ref 40.0, too low"] and lay["score"] == 75 and not lay["ok"], lay
        snd = next(p for p in res["parts"] if p["part"] == "sound")
        assert snd["score"] == 100 and snd["ok"], snd
        assert (ed / cap["stills"]["draft"]).is_file() and (ed / cap["stills"]["ref"]).is_file()
        # fix: the reference's values go into the edit's style.json; then the plan (here: by hand) and a second round
        changed, cut = fix(ed)
        st = json.loads((ed / "style.json").read_text(encoding="utf-8"))
        assert st["captions"]["size_pct"] == 3.1 and st["captions"]["words_per_caption"] == 1 and "zoom" not in st, st   # the rule kept
        assert "captions.size_pct = 3.1" in changed and cut == []
        plan["captions"]["style"].update(size_pct=3.1, y_pct=72.0)
        plan["captions"]["chunks"] = [{"words": [{}]}] * 9
        plan["cards"][0]["box"] = [10, 30, 80, 20]
        (ed / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
        res = check(root, ed)
        assert res["round"] == 2 and all(p["ok"] for p in res["parts"]), [(p["part"], p["score"], p["gaps"]) for p in res["parts"]]
        whole = json.loads((ed / OUT).read_text(encoding="utf-8"))
        assert whole["copy"]["line"] == "copy check 5 of 5 parts match the reference: cut 100%, captions 100%, layout 100%, visuals 100%, sound 100%", whole["copy"]["line"]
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

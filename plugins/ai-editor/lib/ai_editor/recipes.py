#!/usr/bin/env python3
"""Recipes: one per video type. A recipe says how each part of the edit is made, so picking a style is one pick.

    python3 recipes.py list [--root DIR]                      every recipe: id, shape, label
    python3 recipes.py show <id> [--root DIR]                 one recipe as JSON (parts, refs, checks, rules)
    python3 recipes.py auto <video> [--request "..."] [--root DIR]
                                  PICK <id> when the footage and request make the type clear, else
                                  ASK <id> <id> <id> (at most 3, best first) for the question box
    python3 recipes.py save "<name>" <base id> [part=<id> ...] [--root DIR]
                                  a mashup: the base recipe with each named part taken from another recipe
    python3 recipes.py use <edit> <id> [part=<id> ...] [--root DIR]   write <edit>/recipe.json (what the edit used)
    python3 recipes.py from-teardown <creator-teardowns/NAME> "<name>" [--root DIR]
                                  a style from reference videos: the teardown's measured style.json as each part's
                                  settings, its videos as the recipe's reference reels (references.py, measured)
    python3 recipes.py tune <id> <part> key=value ... [--rule "<words>"] [--root DIR]
                                  feedback on one part improves the style: the settings go into the recipe
                                  (custom/recipes/<id>/tune.json) and, with --rule, a taste rule scoped to it
    python3 recipes.py check [--root DIR]                     every library recipe is valid, rules.md at most 20 rules
    python3 recipes.py demo                                   self-check

Where recipes come from (DIR is the library, library.py):
  1. DIR/skill-tree.json (the user's own edit skills, often a link to their repo): each recipe format is one
     recipe; each look of an open format is one recipe (the format that lists it first). A look the tree sets
     "auto-by-aspect" is that shape's default (auto picks it with no question).
  2. DIR/custom/recipes/<id>/ (outside the plugin, so updates never touch it):
       recipe.json   {id, label, what, aspect, types, skill, stills, parts, refs, checks}. Optional when the
                     folder only adds rules.md to a recipe from the tree (same id).
       rules.md      at most 20 rules for this type only, one "- " bullet each. taste.py show --edit hands them over.
     A mashup saved on the page is one of these.
parts: cut, captions, title, layout, visuals, sound. Each {"from": recipe id, "label": shown name, "skill": the skill
that makes it, "preset": a cut preset, "settings": {style.json key: value}} (SETTINGS lists the keys each part owns;
a tree recipe's settings come from the matching creator-teardowns/own-<look>/style.json, a reference recipe's from its
teardown). "More control" on the page sets one setting from another recipe or by hand (mix's settings=); use() writes
the settings that differ from the base recipe, or all of a reference recipe's, into the edit's style.json. A part whose "from" is not the recipe's own id came from another recipe:
run that part with its own skill or preset. checks: names of render checks the edit must pass (check.json).
refs: reference reel ids in DIR/custom/references (references.py); a reference that lists this recipe or one of
its types links itself. stills: real stills of past edits, the only files the page serves (still_file).
Stdlib only.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

TREE = "skill-tree.json"
PARTS = ("cut", "captions", "title", "layout", "visuals", "sound")
PART_NAMES = {"cut": "Cut", "captions": "Captions", "title": "Title", "layout": "Layout", "visuals": "Visuals", "sound": "Sound"}
IMAGE = (".jpg", ".jpeg", ".png", ".webp")
MAX_RULES = 20
BOARD = re.compile(r"board|excalidraw", re.I)
CHECKS = {"9:16": ["captions-in-safe-zone", "face-not-covered", "no-black-frames", "loudness"],
          "16:9": ["face-not-covered", "no-black-frames", "loudness", "text-readable"]}


SETTINGS = {   # part -> [(style.json key, label)]: what "More control" opens, what copycheck fixes
    "cut": [("pace.max_pause_s", "Longest pause (s)"), ("pace.median_shot_s", "Shot length (s)")],
    "captions": [("captions.font_match", "Font"), ("captions.size_pct", "Size (% of height)"),
                 ("captions.y_pct", "Height (% down)"), ("captions.weight", "Weight"), ("captions.case", "Case"),
                 ("captions.color", "Colour"), ("captions.words_per_caption", "Words per caption"),
                 ("captions.animation", "Animation")],
    "title": [("hook.title_on_screen_pct", "Title at the open (% of videos)")],
    "layout": [("face.framing", "Framing"), ("face.y_pct", "Face height (% down)")],
    "visuals": [("graphics.per_min", "Cards a minute"), ("graphics.hold_s", "Card time on screen (s)"),
                ("zoom.per_min", "Zooms a minute"), ("zoom.scale", "Zoom size (x)")],
    "sound": [("sound.sfx_per_min", "Sound effects a minute"), ("sound.music.level_db", "Music level (dB)")],
}


def _get(d, key):
    for k in key.split("."):
        d = d.get(k) if isinstance(d, dict) else None
    return d


def _set(d, key, v):
    *head, last = key.split(".")
    for k in head:
        if not isinstance(d.get(k), dict):
            d[k] = {}
        d = d[k]
    d[last] = v


def settings_from_style(style):
    """{part: {key: value}} from a style.json (measured or written)."""
    return {p: {k: _get(style, k) for k, _ in ks if _get(style, k) is not None} for p, ks in SETTINGS.items()}


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-")[:48]


def _lib(root=None):
    if root:
        return Path(root)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import library
    return library.path(False)


def user_dir(root):
    return Path(root) / "custom" / "recipes"


def _types(aspect, *names):
    t = ["reel"] if aspect == "9:16" else ["youtube"] if aspect == "16:9" else []
    if any(n and BOARD.search(n) for n in names):
        t.append("board")
    if any(n and "demo" in n for n in names):
        t.append("demo")
    return t


def _stills(e):
    out = [x for x in (e.get("examples") or []) if isinstance(x, str)]
    return out or ([e["preview"]] if isinstance(e.get("preview"), str) else [])


def from_tree(t):
    """The tree's formats as recipes (see the module docstring)."""
    if not (isinstance(t, dict) and isinstance(t.get("formats"), list) and isinstance(t.get("looks"), dict)):
        return []
    looks = {k: v for k, v in t["looks"].items() if isinstance(v, dict) and k != "auto-by-aspect"}
    auto = t["looks"].get("auto-by-aspect") or {}
    vis = {k: v for k, v in (t.get("visuals") or {}).items() if isinstance(v, dict)}
    cut_skill = (t.get("cuts") or {}).get("skill")
    fs = [f for f in t["formats"] if isinstance(f, dict) and f.get("id")]
    home = {}   # each look belongs to the format whose default it is, else the first format that lists it
    for f in fs:
        d = (f.get("look") or {}).get("default")
        if d in looks:
            home.setdefault(d, f["id"])
    for f in fs:
        for x in (f.get("look") or {}).get("options") or []:
            home.setdefault(x, f["id"])
    out = []
    for f in fs:
        if f.get("kind") == "recipe":
            rid = f["id"]
            parts = {p: {"from": rid, "label": f.get("label") or rid, "skill": f.get("skill")} for p in PARTS}
            out.append({"id": rid, "label": f.get("label") or rid, "what": f.get("what") or "", "aspect": f.get("aspect"),
                        "format_label": f.get("label") or rid, "types": _types(f.get("aspect"), f.get("skill"), rid), "skill": f.get("skill"),
                        "stills": _stills(f), "parts": parts, "format": rid, "rules_file": f.get("rules")})
            continue
        opts = [x for x in (f.get("look") or {}).get("options") or [] if x in looks]
        v = (f.get("visuals") or {}).get("default")
        for look in opts:
            if home.get(look) != f["id"]:
                continue
            L = looks[look]
            aspect = next((a for a, k in auto.items() if k == look), None) if f.get("aspect") == "any" else f.get("aspect")
            if f.get("aspect") == "any" and not aspect:
                aspect = "9:16"   # ponytail: a non-auto look of an any-shape format counts as tall; give looks an aspect if wrong
            rid = slug(L.get("label") or look)
            name = L.get("label") or look
            parts = {p: {"from": rid, "label": name, "skill": look} for p in ("captions", "title", "layout", "sound")}
            parts["cut"] = {"from": rid, "label": name, "skill": cut_skill, "preset": f.get("cut")}
            parts["visuals"] = {"from": rid, "label": (vis.get(v) or {}).get("label") or name, "skill": v}
            out.append({"id": rid, "label": name, "what": L.get("what") or "", "aspect": aspect,
                        "format_label": f.get("label") or f["id"], "types": _types(aspect, look, f["id"], f.get("label", "").lower()), "skill": look, "stills": _stills(L), "parts": parts,
                        "format": f["id"], "default": auto.get(aspect) == look, "rules_file": f.get("rules")})
    return out


def _read(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def load_all(root=None):
    """Every recipe: the tree's, then the library's (a library folder with the same id adds to or replaces it)."""
    root = _lib(root)
    out = {r["id"]: {**r, "source": "tree"} for r in from_tree(_read(root / TREE))}
    d = user_dir(root)
    for f in sorted(d.iterdir()) if d.is_dir() else []:
        if not f.is_dir():
            continue
        r = _read(f / "recipe.json")
        if isinstance(r, dict) and isinstance(r.get("parts"), dict):
            r = {**r, "id": f.name, "source": "library"}
        elif f.name in out:
            r = out[f.name]
        else:
            continue
        out[f.name] = {**r, "dir": str(f)}
    t = (root / TREE).resolve().parent   # the tree's own repo keeps its skills beside it (docs/skill-tree.json, skills/)
    skills = next((x for x in (t / "skills", t.parent / "skills") if x.is_dir()), t / "skills")
    for r in out.values():
        if r["source"] == "tree":
            st = _own_style(root, r)
            for p, v in settings_from_style(st).items() if st else ():
                r["parts"][p].setdefault("settings", v)
            if not r.get("what"):
                r["what"] = _skill_line(skills, r.get("skill"))
        tune = _read(Path(r["dir"]) / "tune.json") if r.get("dir") else None
        for p, v in (tune or {}).items():   # feedback on a part (tune): the style itself changed
            if p in r.get("parts", {}) and isinstance(v, dict):
                r["parts"][p]["settings"] = {**(r["parts"][p].get("settings") or {}), **v}
        r.setdefault("checks", list(CHECKS.get(r.get("aspect"), CHECKS["9:16"])))
        r.setdefault("refs", [])
        r.setdefault("types", [])
    return list(out.values())


def _own_style(root, r):
    """The user's own measured style for a tree recipe: creator-teardowns/own-<look>*/style.json."""
    d = Path(root) / "creator-teardowns"
    sk = re.sub(r"^[a-z0-9]+-", "", str(r.get("skill") or ""))   # a skill named <owner>-<look>: the look
    for name in dict.fromkeys((r["id"], str(r.get("skill") or ""), sk, re.sub(r"-edit$", "", sk))):
        for f in sorted(d.glob(f"own-{name}*/style.json")) if name and d.is_dir() else []:
            st = _read(f)
            if isinstance(st, dict):
                return st
    return None


def _skill_line(skills, name):
    """A one-line description from a skill's SKILL.md: its first sentence after "Format recipe (...).", up to 90 chars."""
    try:
        t = (Path(skills) / str(name) / "SKILL.md").read_text(encoding="utf-8") if name else ""
    except OSError:
        return ""
    m = re.search(r"^description:\s*[>|]?-?\s*\n?((?:.+\n?)+?)(?:^\S+:|^---)", t, re.M)
    d = re.sub(r"\s+", " ", m.group(1)).strip() if m else ""
    d = re.sub(r"^Format recipe \([^)]*\)\.\s*", "", d)
    d = re.split(r"(?<=[a-z0-9)])\. ", d)[0].rstrip(".")
    return d if len(d) <= 90 else d[:88].rsplit(" ", 1)[0].rstrip(",;:") + "..."


def get(root, rid):
    return next((r for r in load_all(root) if r["id"] == rid), None)


def rules(r):
    """rules.md of a library recipe: its bullets, at most MAX_RULES."""
    f = Path(r["dir"]) / "rules.md" if r.get("dir") else None
    if not f or not f.is_file():
        return []
    return [x[2:].strip() for x in f.read_text(encoding="utf-8").splitlines() if x.startswith("- ")][:MAX_RULES]


def still_file(root, rid, n):
    """The n-th still a recipe names, only when it is an image on disk."""
    r = get(root, rid)
    fs = (r.get("stills") or _used(_lib(root)).get(rid) or []) if r else []
    if not 0 <= n < len(fs):
        return None
    f = Path(fs[n]).expanduser()
    return f if f.suffix.lower() in IMAGE and f.is_file() else None


def _still_urls(r):
    from urllib.parse import quote
    return [f"/recipe/still?id={quote(r['id'])}&n={i}" for i, x in enumerate(r.get("stills") or [])
            if Path(x).expanduser().suffix.lower() in IMAGE and Path(x).expanduser().is_file()]


def for_page(root=None):
    """What Pick a style shows: each recipe's name, line, shape, stills and parts. Never a skill name."""
    rs = load_all(root)
    if not rs:
        return None
    root = _lib(root)
    urls = {r["id"]: _still_urls(r) for r in rs}
    used = _used(root)
    for r in rs:   # a recipe with no stills of its own shows the stills of the last edit made with it
        if not urls[r["id"]] and used.get(r["id"]):
            r["stills"] = used[r["id"]]
            urls[r["id"]] = _still_urls(r)
    cards = []
    for r in rs:
        parts = {}
        for i, p in enumerate(PARTS):
            pt = (r.get("parts") or {}).get(p) or {}
            src = pt.get("from") or r["id"]
            u = urls.get(src) or urls[r["id"]]
            parts[p] = {"from": src, "label": pt.get("label") or r["label"], "still": u[i % len(u)] if u else None,
                        "settings": pt.get("settings") or {}}
        cards.append({"id": r["id"], "label": r["label"], "what": r.get("what") or "", "aspect": r.get("aspect"),
                      "kind": r.get("format_label") if r.get("format_label") != r["label"] else "",
                      "stills": urls[r["id"]], "parts": parts, "mine": r["source"] == "library" and "parts" in (_read(Path(r["dir"]) / "recipe.json") or {}),
                      "default": bool(r.get("default"))})
    return {"cards": cards, "recent": list(used)[:3],
            "parts": [{"id": p, "name": PART_NAMES[p], "settings": [{"key": k, "label": lb} for k, lb in SETTINGS[p]]} for p in PARTS]}


def _used(root):
    """{recipe id: [stills of its newest edit]}, newest edit first (edits/*/recipe.json)."""
    out = {}
    eds = Path(root) / "edits"
    fs = sorted(eds.glob("*/recipe.json"), key=lambda f: f.stat().st_mtime, reverse=True) if eds.is_dir() else []
    for f in fs:
        r = _read(f)
        rid = (r or {}).get("id")
        if rid and rid not in out:
            out[rid] = [str(x) for x in sorted((f.parent / "stills").glob("*.png"))[:3]]
    return out


def mix(root, base, swaps, settings=None):
    """The base recipe with each part in swaps ({part: recipe id}) taken from that recipe, and each setting in settings
    ({part: {key: value or {"from": recipe id}}}) set by hand or from another recipe. ValueError on a bad pick."""
    rs = {r["id"]: r for r in load_all(root)}
    if base not in rs:
        raise ValueError("Pick a style.")
    out = json.loads(json.dumps(rs[base]))
    for p, src in (swaps or {}).items():
        if p not in PARTS:
            raise ValueError(f"There is no part called {p}.")
        if src in (None, "", base):
            continue
        if src not in rs:
            raise ValueError("That style is gone. Pick another.")
        out["parts"][p] = dict(rs[src]["parts"][p])
        out["checks"] = list(dict.fromkeys(out["checks"] + rs[src].get("checks", [])))
    out["set"] = {}
    for p, kv in (settings or {}).items():
        keys = dict(SETTINGS.get(p) or [])
        if p not in PARTS or not isinstance(kv, dict):
            raise ValueError(f"There is no part called {p}.")
        for k, v in kv.items():
            if k not in keys:
                raise ValueError(f"{PART_NAMES[p]} has no setting {k}.")
            if isinstance(v, dict) and "from" in v:
                if v["from"] not in rs:
                    raise ValueError("That style is gone. Pick another.")
                v = ((rs[v["from"]]["parts"].get(p) or {}).get("settings") or {}).get(k)
            if v in (None, ""):
                continue
            out["parts"][p].setdefault("settings", {})[k] = v
            out["set"].setdefault(p, {})[k] = v
    out["base"] = base
    out["swaps"] = {p: s for p, s in (swaps or {}).items() if s not in (None, "", base)}
    return out


def save(root, name, base, swaps, settings=None):
    """A mashup saved as a new library recipe. Returns it. ValueError when the name is empty or taken."""
    root = _lib(root)
    rid = slug(name)
    if not rid:
        raise ValueError("Give it a name.")
    if get(root, rid):
        raise ValueError("A style with that name already exists.")
    r = mix(root, base, swaps, settings)
    d = user_dir(root) / rid
    d.mkdir(parents=True)
    keep = {k: r[k] for k in ("aspect", "types", "skill", "stills", "parts", "refs", "checks") if k in r}
    what = ", ".join([f"{PART_NAMES[p].lower()} from {r['parts'][p]['label']}" for p in r["swaps"]]
                     + [f"your own {PART_NAMES[p].lower()} settings" for p in r["set"] if p not in r["swaps"]])
    rec = {"id": rid, "label": str(name).strip()[:60], "what": f"{r['label']} with {what}" if what else r.get("what", ""),
           "mashup_of": base, **keep}
    (d / "recipe.json").write_text(json.dumps(rec, indent=1), encoding="utf-8")
    base_rules = rules(get(root, base))
    (d / "rules.md").write_text(f"# {rec['label']}\n\nRules for this style only. At most {MAX_RULES}.\n\n"
                                + "".join(f"- {x}\n" for x in base_rules), encoding="utf-8")
    return get(root, rid)


def use(root, edit, rid, swaps=None, settings=None):
    """<edit>/recipe.json: the recipe the edit used (swaps and settings applied), so taste, review and Claude read one
    file. The settings that differ from the base (swapped parts, set by hand), or every setting of a recipe made from
    reference videos, go into <edit>/style.json, which plan.py reads."""
    r = mix(root, rid, swaps, settings)
    r.pop("dir", None)
    Path(edit).mkdir(parents=True, exist_ok=True)
    (Path(edit) / "recipe.json").write_text(json.dumps(r, indent=1), encoding="utf-8")
    apply = {}
    for p, pt in r["parts"].items():
        if r.get("teardown") or p in r["swaps"]:
            apply.update(pt.get("settings") or {})
        apply.update((r["set"].get(p) or {}))
    if apply:
        sp = Path(edit) / "style.json"
        st = _read(sp) or {}
        for k, v in apply.items():
            _set(st, k, v)
        sp.write_text(json.dumps(st, indent=1), encoding="utf-8")
    return r


def from_teardown(root, tdir, name, refs=None):
    """A recipe made from reference videos: the teardown's measured style.json is each part's settings; its videos
    are the reference reels (references.from_teardown, measured). Returns the recipe."""
    import references
    root, tdir = _lib(root), Path(tdir)
    st = _read(tdir / "style.json")
    if not isinstance(st, dict):
        raise ValueError(f"no style.json in {tdir}: run the teardown first")
    rid = slug(name)
    if not rid:
        raise ValueError("Give it a name.")
    if get(root, rid):
        raise ValueError("A style with that name already exists.")
    aspect = st.get("aspect") or "9:16"
    sets = settings_from_style(st)
    label = str(name).strip()[:60]
    rec = {"id": rid, "label": label, "what": str(st.get("format") or "Measured from your reference videos")[:90],
           "aspect": aspect, "types": _types(aspect, st.get("format") or ""), "skill": None, "teardown": str(tdir),
           "style": str(tdir / "style.json"), "parts": {p: {"from": rid, "label": label, "settings": sets[p]} for p in PARTS},
           "checks": list(CHECKS.get(aspect, CHECKS["9:16"]))}
    d = user_dir(root) / rid
    d.mkdir(parents=True)
    (d / "recipe.json").write_text(json.dumps(rec, indent=1), encoding="utf-8")
    (d / "rules.md").write_text(f"# {label}\n\nRules for this style only. At most {MAX_RULES}.\n\n", encoding="utf-8")
    try:
        ids = references.from_teardown(root, tdir, [rid], rows=refs)
    except Exception:
        import shutil
        shutil.rmtree(d, ignore_errors=True)
        raise
    rec["refs"] = ids
    frames = [sorted((references.ref_dir(root) / i / "frames").glob("*.jpg")) for i in ids[:3]]
    rec["stills"] = [str(f[len(f) // 2]) for f in frames if f]   # the middle of each reference reel
    (d / "recipe.json").write_text(json.dumps(rec, indent=1), encoding="utf-8")
    return get(root, rid)


def tune(root, rid, part, values, rule=None):
    """Feedback on one part improves the style: values ({key: value}) into custom/recipes/<id>/tune.json, and with
    rule, a taste rule scoped to this recipe (one rule a setting). Returns the recipe."""
    root = _lib(root)
    r = get(root, rid)
    if not r:
        raise ValueError(f"no recipe {rid}")
    keys = dict(SETTINGS.get(part) or [])
    bad = [k for k in values if k not in keys]
    if part not in PARTS or bad:
        raise ValueError(f"{part} has no setting {', '.join(bad)}" if bad else f"There is no part called {part}.")
    d = user_dir(root) / rid
    d.mkdir(parents=True, exist_ok=True)
    t = _read(d / "tune.json") or {}
    t.setdefault(part, {}).update(values)
    (d / "tune.json").write_text(json.dumps(t, indent=1), encoding="utf-8")
    if rule:
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from ai_editor import taste
        for k, v in values.items():
            taste.add({"cut": "Cut", "captions": "Captions", "title": "Captions", "sound": "Sound"}.get(part, "Visuals"),
                      rule, k, v, scope=f"recipe:{rid}")
    return get(root, rid)


def of_edit(edit):
    """The recipe an edit used, or None."""
    r = _read(Path(edit) / "recipe.json") if edit else None
    return r if isinstance(r, dict) and r.get("id") else None


WORDS = {"demo": ("demo", "screen share", "screen recording", "walkthrough", "tutorial"),
         "board": ("board", "explained", "diagram", "whiteboard", "excalidraw"),
         "youtube": ("youtube", "long form", "long-form", "video essay"),
         "reel": ("reel", "short", "tiktok", "shorts")}


def auto(root, aspect, duration=0, request=""):
    """{"pick": id, "why"} when the type is clear, else {"ask": [up to 3 ids]}. Clear: the request names one
    recipe (its name or its type words), or, with no request, a tall take with a tall default recipe, or a wide
    take under 2 minutes with a wide default."""
    rs = [r for r in load_all(root) if r.get("aspect") in (aspect, "any", None)] or load_all(root)
    q = " " + re.sub(r"[^a-z0-9 ]+", " ", (request or "").lower()) + " "
    scores = {}
    for r in rs:
        name = re.sub(r"[^a-z0-9 ]+", " ", r["label"].lower()).split()
        fmt = re.sub(r"[^a-z0-9 ]+", " ", (r.get("format_label") or "").lower()).split()
        s = 3 * (f" {' '.join(name)} " in q) + sum(f" {w} " in q for w in dict.fromkeys(name + fmt) if len(w) > 3 and w not in ("youtube", "reel"))
        s += sum(any(w in q for w in WORDS.get(t, ())) for t in r.get("types") or [])
        scores[r["id"]] = s
    best = sorted(rs, key=lambda r: (-scores[r["id"]], not r.get("default")))
    top = scores[best[0]["id"]] if best else 0
    if top and sum(1 for r in best if scores[r["id"]] == top) == 1:
        return {"pick": best[0]["id"], "why": "the request names it"}
    if not request.strip():
        d = next((r for r in rs if r.get("default")), None)
        if d and (aspect == "9:16" or (duration or 0) <= 120):
            return {"pick": d["id"], "why": f"a {'tall' if aspect == '9:16' else 'short wide'} talking take"}
    return {"ask": [r["id"] for r in best[:3]]}


def probe(video):
    """(aspect, seconds) of a video, from ffprobe."""
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height:stream_side_data=rotation:format=duration", "-of", "json", str(video)],
                         capture_output=True, text=True).stdout
    d = json.loads(out or "{}")
    s = (d.get("streams") or [{}])[0]
    w, h = s.get("width") or 0, s.get("height") or 0
    if any(abs(int(x.get("rotation") or 0)) == 90 for x in s.get("side_data_list") or []):
        w, h = h, w
    return ("9:16" if h > w else "16:9"), float((d.get("format") or {}).get("duration") or 0)


def check(root=None):
    """Problems in the library's recipes (an empty list is fine)."""
    out = []
    for r in load_all(root):
        if r["source"] != "library":
            continue
        miss = [p for p in PARTS if p not in (r.get("parts") or {})]
        if miss:
            out.append(f"{r['id']}: no {', '.join(miss)}")
        f = Path(r["dir"]) / "rules.md"
        n = sum(1 for x in f.read_text(encoding="utf-8").splitlines() if x.startswith("- ")) if f.is_file() else 0
        if n > MAX_RULES:
            out.append(f"{r['id']}: rules.md has {n} rules, at most {MAX_RULES}")
    return out


def demo():
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        r = Path(td)
        assert load_all(r) == [] and for_page(r) is None
        img = r / "a.jpg"
        img.write_bytes(b"\xff\xd8x")
        (r / "secret.txt").write_text("no", encoding="utf-8")
        t = {"formats": [
            {"id": "talk", "label": "Talking reel", "kind": "open", "aspect": "any", "cut": "tight",
             "look": {"default": "auto-by-aspect", "options": ["look-a", "look-b", "look-c"]},
             "visuals": {"default": "real", "options": ["real"]}},
            {"id": "yt", "label": "YouTube demo", "kind": "open", "aspect": "16:9", "cut": "long",
             "look": {"default": "board-look", "options": ["board-look", "look-a"]}, "visuals": {"default": "real"}},
            {"id": "rec", "label": "Fact or cap", "kind": "recipe", "aspect": "9:16", "skill": "rec-skill",
             "examples": [str(img), str(r / "secret.txt"), str(r / "gone.jpg")]}],
             "cuts": {"skill": "cut-skill", "presets": {"tight": "jump cut", "long": "long"}},
             "looks": {"auto-by-aspect": {"9:16": "look-b", "16:9": "look-a"},
                       "look-a": {"label": "Talking head", "what": "wide"}, "look-b": {"label": "Just talking", "preview": str(img)},
                       "look-c": {"label": "Cards"}, "board-look": {"label": "Glass board"}},
             "visuals": {"real": {"label": "Real screenshots"}}}
        (r / TREE).write_text(json.dumps(t), encoding="utf-8")
        rs = {x["id"]: x for x in load_all(r)}
        # every look once, every recipe format once; the auto-by-aspect looks are their shape's default
        assert set(rs) == {"talking-head", "just-talking", "cards", "glass-board", "rec"}, set(rs)
        assert rs["just-talking"]["aspect"] == "9:16" and rs["just-talking"]["default"] and rs["talking-head"]["aspect"] == "16:9"
        assert rs["glass-board"]["types"] == ["youtube", "board", "demo"] and rs["rec"]["types"] == ["reel"]
        assert rs["just-talking"]["parts"]["cut"] == {"from": "just-talking", "label": "Just talking", "skill": "cut-skill", "preset": "tight"}
        assert rs["rec"]["parts"]["visuals"]["skill"] == "rec-skill" and rs["rec"]["checks"] == CHECKS["9:16"]
        # only stills a recipe names, and only images on disk
        assert still_file(r, "rec", 0) == img and still_file(r, "rec", 1) is None and still_file(r, "rec", 9) is None
        p = for_page(r)
        c = {x["id"]: x for x in p["cards"]}
        assert len(c["rec"]["stills"]) == 1 and c["just-talking"]["parts"]["layout"]["still"] == c["just-talking"]["stills"][0]
        assert "skill" not in json.dumps(p) and "rec-skill" not in json.dumps(p)   # never a skill name on the page
        # a mashup: keep Just talking, take the visuals from Fact or cap; saved as a library recipe with its own rules.md
        m = mix(r, "just-talking", {"visuals": "rec", "cut": "just-talking"})
        assert m["parts"]["visuals"]["from"] == "rec" and m["swaps"] == {"visuals": "rec"}
        for bad in (("nope", {}), ("just-talking", {"hair": "rec"}), ("just-talking", {"visuals": "gone"})):
            try:
                mix(r, *bad)
                raise AssertionError(bad)
            except ValueError:
                pass
        s = save(r, "Talk with facts", "just-talking", {"visuals": "rec"})
        assert s["id"] == "talk-with-facts" and s["source"] == "library" and s["parts"]["visuals"]["skill"] == "rec-skill"
        assert s["what"] == "Just talking with visuals from Fact or cap", s["what"]
        assert (Path(s["dir"]) / "rules.md").is_file() and for_page(r)["cards"][-1]["mine"]
        try:
            save(r, "talk with facts!", "rec", {})
            raise AssertionError("same name twice")
        except ValueError:
            pass
        # a library folder with only rules.md adds rules to a tree recipe; more than 20 is flagged
        jd = user_dir(r) / "just-talking"
        jd.mkdir()
        (jd / "rules.md").write_text("".join(f"- rule {i}\n" for i in range(25)), encoding="utf-8")
        j = get(r, "just-talking")
        assert j["source"] == "tree" and len(rules(j)) == MAX_RULES and check(r) == []   # tree recipes are not linted
        (user_dir(r) / "talk-with-facts" / "rules.md").write_text("".join(f"- r{i}\n" for i in range(21)), encoding="utf-8")
        assert check(r) == ["talk-with-facts: rules.md has 21 rules, at most 20"]
        # the edit records what it used
        ed = r / "edits" / "a"
        use(r, ed, "just-talking", {"sound": "cards"})
        assert of_edit(ed)["parts"]["sound"]["from"] == "cards" and of_edit(ed)["id"] == "just-talking" and of_edit(r) is None
        # settings: a tree recipe's parts carry the user's own measured style (creator-teardowns/own-<look>)
        own = r / "creator-teardowns" / "own-just-talking"
        own.mkdir(parents=True)
        (own / "style.json").write_text(json.dumps({"captions": {"size_pct": 3.6, "y_pct": 73.3, "font_match": "TikTok Sans"},
                                                    "zoom": {"per_min": 4}}), encoding="utf-8")
        j = get(r, "just-talking")
        assert j["parts"]["captions"]["settings"] == {"captions.size_pct": 3.6, "captions.y_pct": 73.3, "captions.font_match": "TikTok Sans"}
        assert j["parts"]["visuals"]["settings"] == {"zoom.per_min": 4}
        # a description line from the tree repo's skill when the tree has none
        sk = r / "skills" / "rec-skill"
        sk.mkdir(parents=True)
        (sk / "SKILL.md").write_text("---\nname: rec-skill\ndescription: >\n  Format recipe (fixes cut, look and visuals in one pick).\n"
                                     "  Edits a take into a quick verdict reel. Uses paper cards.\nlicense: MIT\n---\n", encoding="utf-8")
        assert get(r, "rec")["what"] == "Edits a take into a quick verdict reel", get(r, "rec")["what"]
        # More control: one setting by hand, one from another recipe; use() writes them into the edit's style.json
        e2 = r / "edits" / "b"
        e2.mkdir(parents=True)
        (e2 / "style.json").write_text(json.dumps({"captions": {"size_pct": 5, "color": "#FFFFFF"}}), encoding="utf-8")
        m = use(r, e2, "rec", {}, {"captions": {"captions.size_pct": 3.1, "captions.y_pct": {"from": "just-talking"}}})
        st = json.loads((e2 / "style.json").read_text(encoding="utf-8"))
        assert st["captions"] == {"size_pct": 3.1, "color": "#FFFFFF", "y_pct": 73.3} and m["set"]["captions"]["captions.y_pct"] == 73.3, st
        for bad in ({"captions": {"hair": 1}}, {"captions": {"captions.y_pct": {"from": "gone"}}}):
            try:
                mix(r, "rec", {}, bad)
                raise AssertionError(bad)
            except ValueError:
                pass
        # feedback on a part tunes the recipe itself
        assert tune(r, "just-talking", "captions", {"captions.size_pct": 3.3})["parts"]["captions"]["settings"]["captions.size_pct"] == 3.3
        # the last used styles come first, with the stills of their newest edit
        (ed / "stills").mkdir()
        (ed / "stills" / "01.png").write_bytes(b"x")
        pg = for_page(r)
        assert pg["recent"][0] in ("just-talking", "rec") and "just-talking" in pg["recent"]
        assert pg["parts"][1]["settings"][0] == {"key": "captions.font_match", "label": "Font"}
        # a style from reference videos: the teardown's measured style.json, its videos as measured reference reels
        td_ = r / "creator-teardowns" / "someone"
        (td_ / "video").mkdir(parents=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=180x320:rate=30", "-t", "2",
                        "-pix_fmt", "yuv420p", str(td_ / "video" / "v1.mp4")], check=True)
        (td_ / "style.json").write_text(json.dumps({"aspect": "9:16", "format": "talking-head reels, one-word captions",
                                                    "captions": {"size_pct": 3.1, "words_per_caption": 1}}), encoding="utf-8")
        fr = from_teardown(r, td_, "Like someone", refs=[{"id": "v1", "size_pct": 3.1}])
        assert fr["id"] == "like-someone" and fr["refs"] == ["someone-v1"] and fr["what"] == "talking-head reels, one-word captions"
        assert fr["parts"]["captions"]["settings"] == {"captions.size_pct": 3.1, "captions.words_per_caption": 1} and fr["stills"]
        e3 = r / "edits" / "c"
        use(r, e3, "like-someone")
        assert json.loads((e3 / "style.json").read_text(encoding="utf-8"))["captions"]["words_per_caption"] == 1
        # auto: a tall take with no request is the tall default; a long wide take asks (at most 3); the request wins
        assert auto(r, "9:16")["pick"] == "just-talking"
        assert auto(r, "16:9", 60)["pick"] == "talking-head"
        a = auto(r, "16:9", 900)
        assert "ask" in a and len(a["ask"]) <= 3 and a["ask"][0] == "talking-head", a
        assert auto(r, "16:9", 900, "a demo of the new feature")["pick"] == "glass-board"
        assert auto(r, "9:16", 30, "fact or cap on this claim")["pick"] == "rec"
    print("recipes demo ok")


def _val(v):
    try:
        return json.loads(v)
    except ValueError:
        return v


def main():
    a = sys.argv[1:]
    flag = lambda k: a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else None
    root = _lib(flag("--root"))
    pos = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or a[i - 1] not in ("--root", "--request", "--rule"))]
    swaps = dict(x.split("=", 1) for x in pos if "=" in x)
    pos = [x for x in pos if "=" not in x]
    cmd = pos[0] if pos else ""
    if cmd == "demo":
        return demo()
    if cmd == "list":
        for r in load_all(root):
            print(f"{r['id']:28} {r.get('aspect') or 'any':5} {r['label']}" + ("  (default)" if r.get("default") else ""))
    elif cmd == "show" and len(pos) == 2:
        r = get(root, pos[1])
        if not r:
            sys.exit(f"no recipe {pos[1]}")
        print(json.dumps({**r, "rules": rules(r)}, indent=1))
    elif cmd == "auto" and len(pos) == 2:
        aspect, dur = probe(pos[1])
        res = auto(root, aspect, dur, flag("--request") or "")
        print(f"PICK {res['pick']} ({res['why']})" if "pick" in res else "ASK " + " ".join(res["ask"]))
    elif cmd == "save" and len(pos) == 3:
        try:
            r = save(root, pos[1], pos[2], swaps)
        except ValueError as e:
            sys.exit(str(e))
        print(f"saved {r['id']} -> {r['dir']}")
    elif cmd == "use" and len(pos) == 3:
        r = use(root, pos[1], pos[2], swaps)
        print(f"{Path(pos[1]) / 'recipe.json'}: {r['label']}" + "".join(f", {p} from {s}" for p, s in r["swaps"].items()))
    elif cmd == "from-teardown" and len(pos) == 3:
        try:
            r = from_teardown(root, pos[1], pos[2])
        except ValueError as e:
            sys.exit(str(e))
        print(f"saved {r['id']} with {len(r['refs'])} reference reels -> {r['dir']}")
    elif cmd == "tune" and len(pos) == 3 and swaps:
        try:
            r = tune(root, pos[1], pos[2], {k: _val(v) for k, v in swaps.items()}, flag("--rule"))
        except ValueError as e:
            sys.exit(str(e))
        print(f"{r['label']}: {pos[2]} " + ", ".join(f"{k} = {v}" for k, v in swaps.items()))
    elif cmd == "check":
        bad = check(root)
        print("\n".join(bad) or "recipes ok")
        sys.exit(1 if bad else 0)
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == "__main__":
    main()

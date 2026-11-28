#!/usr/bin/env python3
"""One reference library: every reference reel is one folder, linked to the recipes it shows.

    python3 references.py add <video file> --copy "<what to copy>" --recipe <id or type> [--recipe ...]
                              [--link <url>] [--id <name>] [--root DIR]
                              a reel into DIR/custom/references/<id>/: the video, frames/ (2 a second) and
                              sheet.jpg (those frames as one contact sheet)
    python3 references.py from-teardown <creator-teardowns/NAME> --recipe <id or type> [--recipe ...] [--root DIR]
                              every video a teardown downloaded becomes a reference, with its measures
                              (measured.json: creator-teardown match.py's row: captions, cut, zooms, cards, sound)
    python3 references.py measure <id> [--root DIR]   measure one reference's video (match.py, a minute or two)
    python3 references.py list [--recipe <id>] [--root DIR]   every reference, or the ones a recipe links
    python3 references.py compare <edit> [--ref <id>] [--root DIR]
                              <edit>/stills/vs-<ref>.jpg: the draft's stills on top, the reference's stills under
                              them at the same points in the video. Without --ref, every reference of the edit's
                              recipe (<edit>/recipe.json). Prints each file it wrote.
    python3 references.py demo                                self-check

A folder: reference.json {id, link, video, copy, recipes: [recipe ids or types], added}, the video, frames/, sheet.jpg,
and measured.json once measured (copycheck.py compares a draft's plan with it).
A recipe's references: the ones whose "recipes" name its id, its mashup base or one of its types (reel, youtube,
board, demo), plus the ids in its own "refs". The style edit's stills round reads the compare sheet before the user
sees the stills (style-edit SKILL.md). Needs ffmpeg. Stdlib only.
"""
import datetime
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import recipes  # noqa: E402

FPS = 2
COLS = 8
SHEET = 48   # stills on a contact sheet at most
H = 480   # height of each still on a compare sheet


def ref_dir(root):
    return Path(root) / "custom" / "references"


def all_refs(root):
    d = ref_dir(root)
    out = []
    for f in sorted(d.iterdir()) if d.is_dir() else []:
        try:
            r = json.loads((f / "reference.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        out.append({**r, "id": f.name, "dir": str(f)})
    return out


def for_recipe(root, rec):
    """The references a recipe (a recipes.py dict, or an edit's recipe.json) links."""
    keys = {rec.get("id"), rec.get("mashup_of"), rec.get("base"), *(rec.get("types") or [])} - {None}
    own = set(rec.get("refs") or [])
    return [r for r in all_refs(root) if r["id"] in own or keys & set(r.get("recipes") or [])]


def _run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(p.stderr.strip().splitlines()[-1] if p.stderr.strip() else "ffmpeg failed")


def add(root, video, copy, recipe_ids, link="", rid=None):
    """A reel into the library. Returns its reference.json dict."""
    video = Path(video)
    if not video.is_file():
        raise ValueError(f"no video at {video}")
    if not recipe_ids:
        raise ValueError("Link it to at least one recipe (--recipe).")
    rid = recipes.slug(rid or video.stem)
    d = ref_dir(root) / rid
    if d.exists():
        raise ValueError(f"a reference called {rid} already exists")
    (d / "frames").mkdir(parents=True)
    try:
        dst = d / ("video" + video.suffix.lower())
        shutil.copy2(video, dst)
        _run(["ffmpeg", "-v", "error", "-y", "-i", str(dst), "-vf", f"fps={FPS},scale=-2:{H}", "-q:v", "4",
              str(d / "frames" / "%04d.jpg")])
        n = len(list((d / "frames").glob("*.jpg")))
        step = max(1, -(-n // SHEET))   # a long video: every step-th frame, so the sheet stays one readable image
        k = -(-n // step)
        rows = max(1, -(-k // COLS))
        _run(["ffmpeg", "-v", "error", "-y", "-framerate", "1", "-i", str(d / "frames" / "%04d.jpg"), "-vf",
              f"select='not(mod(n\\,{step}))',scale=-2:240,tile={COLS}x{rows}:padding=4:color=black", "-frames:v", "1",
              str(d / "sheet.jpg")])
    except Exception:
        shutil.rmtree(d, ignore_errors=True)
        raise
    r = {"id": rid, "link": link, "video": dst.name, "copy": copy, "recipes": list(dict.fromkeys(recipe_ids)),
         "added": datetime.date.today().isoformat()}
    (d / "reference.json").write_text(json.dumps(r, indent=1), encoding="utf-8")
    return r


MATCH = Path(__file__).resolve().parents[3] / "creator-teardown" / "skills" / "creator-teardown" / "scripts"


def _match(*args):
    """creator-teardown's match.py with the editor's venv (numpy), as JSON."""
    p = subprocess.run([sys.executable, str(MATCH / "run.py"), "match.py", *map(str, args)], capture_output=True, text=True,
                       cwd=MATCH)
    if p.returncode:
        raise RuntimeError((p.stderr or p.stdout).strip()[-600:] or "match.py failed")
    return json.loads(p.stdout.strip().splitlines()[-1])


def measure(root, rid):
    """measured.json for one reference: its video measured the way a teardown measures. Returns the row."""
    r = next((x for x in all_refs(root) if x["id"] == rid), None)
    if not r:
        raise ValueError(f"no reference {rid}")
    row = _match("measure", Path(r["dir"]) / r["video"])
    (Path(r["dir"]) / "measured.json").write_text(json.dumps(row, indent=1), encoding="utf-8")
    return row


def from_teardown(root, tdir, recipe_ids, rows=None):
    """Every video of a teardown as a reference reel with its measures. Returns the reference ids (new or kept)."""
    tdir = Path(tdir)
    if rows is None:
        rows = _match("rows", tdir)
    meta = {}
    try:
        meta = {v.get("id"): v for v in json.loads((tdir / "videos.json").read_text(encoding="utf-8")).get("videos") or []}
    except (OSError, ValueError, AttributeError):
        pass
    out = []
    for row in rows:
        vid = row.get("id")
        rid = recipes.slug(f"{tdir.name}-{vid}")
        if not (ref_dir(root) / rid).exists():
            add(root, tdir / "video" / f"{vid}.mp4", f"measured from {tdir.name}", recipe_ids,
                (meta.get(vid) or {}).get("url") or "", rid)
        (ref_dir(root) / rid / "measured.json").write_text(json.dumps(row, indent=1, default=str), encoding="utf-8")
        out.append(rid)
    return out


def _draft_stills(edit, n):
    """Up to n stills of the draft: stills/*.png (edit.py stills), else n frames of render.mp4 or cut.mp4."""
    s = sorted(p for p in (Path(edit) / "stills").glob("*.png") if not p.name.startswith("vs-")) if (Path(edit) / "stills").is_dir() else []
    if s:
        return [s[round(i * (len(s) - 1) / max(1, n - 1))] for i in range(min(n, len(s)))]
    v = next((Path(edit) / f for f in ("render.mp4", "cut.mp4") if (Path(edit) / f).is_file()), None)
    if not v:
        return []
    out = Path(edit) / "stills"
    out.mkdir(exist_ok=True)
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(v)],
                               capture_output=True, text=True).stdout.strip() or 0)
    fs = []
    for i in range(n):
        f = out / f"vs-draft-{i}.jpg"
        _run(["ffmpeg", "-v", "error", "-y", "-ss", f"{dur * (i + 0.5) / n:.2f}", "-i", str(v), "-frames:v", "1", str(f)])
        fs.append(f)
    return fs


def _tall(f):
    o = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                        "-of", "csv=p=0", str(f)], capture_output=True, text=True).stdout.strip().split(",")
    return len(o) == 2 and int(o[1]) > int(o[0])


def compare(root, edit, ref, n=6):
    """<edit>/stills/vs-<ref>.jpg: draft stills over the reference's at the same points. Returns the path."""
    frames = sorted((Path(ref["dir"]) / "frames").glob("*.jpg"))
    draft = _draft_stills(edit, n)
    if not frames or not draft:
        raise ValueError("nothing to compare: no draft stills or no reference frames")
    k = len(draft)
    pick = [frames[round(i * (len(frames) - 1) / max(1, k - 1))] for i in range(k)]
    ins = [x for f in draft + pick for x in ("-i", str(f))]
    box = f"{H * 9 // 16}:{H}" if all(_tall(f) for f in draft[:1] + pick[:1]) else f"{H * 16 // 9}:{H}"
    sc = "".join(f"[{i}:v]scale={box}:force_original_aspect_ratio=decrease,pad={box}:(ow-iw)/2:(oh-ih)/2,setsar=1[v{i}];"
                 for i in range(2 * k))   # every still in the same box, so both rows are the same width
    row = lambda a: "".join(f"[v{i}]" for i in a)
    hs = (f"{row(range(k))}hstack=inputs={k}[top];{row(range(k, 2 * k))}hstack=inputs={k}[bot];" if k > 1
          else "[v0]null[top];[v1]null[bot];")
    out = Path(edit) / "stills" / f"vs-{ref['id']}.jpg"
    out.parent.mkdir(parents=True, exist_ok=True)
    _run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex",
          sc + hs + "[top][bot]vstack", "-frames:v", "1", str(out)])
    return out


def demo():
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        v = root / "reel.mp4"
        _run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=360x640:rate=30", "-t", "3", "-pix_fmt", "yuv420p", str(v)])
        r = add(root, v, "box title under the chin, one cut every 2 s", ["just-talking", "reel"], "https://example.com/r/1")
        d = ref_dir(root) / "reel"
        assert r["id"] == "reel" and len(list((d / "frames").glob("*.jpg"))) == 6 and (d / "sheet.jpg").is_file()
        for bad in ((v, "x", []), (root / "gone.mp4", "x", ["reel"]), (v, "x", ["reel"])):   # no recipe, no file, same id
            try:
                add(root, *bad)
                raise AssertionError(bad)
            except ValueError:
                pass
        assert [x["id"] for x in for_recipe(root, {"id": "cards", "types": ["reel"]})] == ["reel"]
        assert for_recipe(root, {"id": "glass-board", "types": ["youtube", "board"]}) == []
        assert [x["id"] for x in for_recipe(root, {"id": "x", "refs": ["reel"]})] == ["reel"]
        ed = root / "edits" / "a"
        ed.mkdir(parents=True)
        _run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "smptebars=size=360x640:rate=30", "-t", "4", "-pix_fmt", "yuv420p", str(ed / "cut.mp4")])
        out = compare(root, ed, all_refs(root)[0], n=4)
        w, h = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                               "-of", "csv=p=0", str(out)], capture_output=True, text=True).stdout.strip().split(",")
        # a teardown's videos come in with their measures (rows passed in: match.py needs the editor's venv)
        td_ = root / "creator-teardowns" / "someone"
        (td_ / "video").mkdir(parents=True)
        shutil.copy2(v, td_ / "video" / "abc.mp4")
        (td_ / "videos.json").write_text(json.dumps({"videos": [{"id": "abc", "url": "https://example.com/v/abc"}]}), encoding="utf-8")
        ids = from_teardown(root, td_, ["my-style"], rows=[{"id": "abc", "size_pct": 3.1, "captions": True}])
        m = json.loads((ref_dir(root) / "someone-abc" / "measured.json").read_text(encoding="utf-8"))
        assert ids == ["someone-abc"] and m["size_pct"] == 3.1 and all_refs(root)[1]["link"] == "https://example.com/v/abc"
        assert from_teardown(root, td_, ["my-style"], rows=[{"id": "abc", "size_pct": 3.2}]) == ids   # again: kept, re-measured
        assert out.name == "vs-reel.jpg" and int(h) == 2 * H and int(w) == 4 * (H * 9 // 16), (w, h)
    print("references demo ok")


def main():
    a = sys.argv[1:]
    flag = lambda k: a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else None
    many = lambda k: [a[i + 1] for i, x in enumerate(a) if x == k and i + 1 < len(a)]
    vals = {"--copy", "--recipe", "--link", "--id", "--root", "--ref"}
    pos = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or a[i - 1] not in vals)]
    root = recipes._lib(flag("--root"))
    cmd = pos[0] if pos else ""
    try:
        if cmd == "demo":
            return demo()
        if cmd == "add" and len(pos) == 2:
            r = add(root, pos[1], flag("--copy") or "", many("--recipe"), flag("--link") or "", flag("--id"))
            print(f"added {r['id']} -> {ref_dir(root) / r['id']}")
        elif cmd == "from-teardown" and len(pos) == 2:
            for i in from_teardown(root, pos[1], many("--recipe")):
                print(f"{i} -> {ref_dir(root) / i}")
        elif cmd == "measure" and len(pos) == 2:
            row = measure(root, pos[1])
            print(json.dumps({k: v for k, v in row.items() if v is not None}))
        elif cmd == "list":
            rec = recipes.get(root, flag("--recipe")) if flag("--recipe") else None
            for r in for_recipe(root, rec) if rec else all_refs(root):
                print(f"{r['id']:28} {', '.join(r.get('recipes') or []):30} {r.get('copy', '')}")
        elif cmd == "compare" and len(pos) == 2:
            refs = [r for r in all_refs(root) if r["id"] == flag("--ref")] if flag("--ref") else \
                for_recipe(root, recipes.of_edit(pos[1]) or {})
            if not refs:
                sys.exit("no reference for this edit: add one with references.py add, linked to its recipe")
            for r in refs:
                print(compare(root, pos[1], r), "|", r.get("copy", ""))
        else:
            print(__doc__)
            sys.exit(2)
    except (ValueError, RuntimeError) as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()

"""Built-in styles: the sample styles shipped with the editor, offered to every hosted account.

The presets in `plugins/ai-editor/presets/styles/<handle>/style.json` are the source of truth (the
same `sample: true` styles the desktop editor lists on Pick a style). Nothing is copied into this
module: adding a preset there adds it here. A preset is translated once into hosted guidance (the
closed block set `edits.guidance_dict` accepts, plus a complete six-field caption block) and gets a
deterministic style id and a content-derived version, so every account adds the same style under the
same identity and an edit pinned to it resolves exactly like a style the account saved itself.

Adding is materialization, not a virtual catalog entry: `api.app` registers the translated guidance
in the caller's own catalog through the existing saved-style catalog, after which pinning, styling
and learning need no built-in special cases.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

PRESETS = Path(__file__).resolve().parents[1] / "plugins" / "ai-editor" / "presets" / "styles"
_HANDLE = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
_CASES = ("upper", "lower", "sentence")
# Caption position when a preset leaves it out: the renderer's own fallback (presets.py uses 66).
_DEFAULT_Y_PCT = 66

_BLOCKS = ("face", "graphics", "motion", "pace", "zoom", "camera", "grade", "layout", "sound",
           "look", "hook", "transitions", "card_kinds")

# Indonesian display copy for the preset `about` lines (the English text stays the preset's own).
ABOUT_ID = {
    "sample-card-edit": (
        "Kartu judul putih polos membukanya di dada. Lalu muncul kartu tiap beberapa detik di bidang "
        "lebar di atas kepalamu, terselip di belakang rambut: kebanyakan animasi dari yang kamu "
        "katakan (penghitung suka yang berjalan, bilah progres yang terisi, alur yang tergambar, "
        "sebelum dan sesudah, aplikasi yang sedang dipakai), dan halaman atau aplikasi asli hanya "
        "saat halamannya memang intinya. Tidak ada kartu berisi kata. Caption satu kata putih polos "
        "di bawah dagu. Beberapa kalimat tidak mendapat kartu sama sekali."),
    "sample-50-50": (
        "Visual menguasai bagian atas frame dan kamu di bagian bawah, berganti tiap beat, di atas "
        "latar kertas: animasi yang dibuat untuk tiap kalimat mengisi panel atas, lalu wajahmu "
        "mengisi frame penuh lagi dalam 8 detik. Angka yang kamu sebut menjadi penghitung yang naik "
        "ke angka itu. Halaman asli hanya saat itu membuktikan kalimatnya. Caption satu kata putih "
        "polos di garis batasnya."),
    "sample-motion-design": (
        "Satu kanvas hampir hitam yang digeser kamera. Saat kamu menyebut alat, ubin gelap bertepi "
        "perak dengan logo aslinya mendarat tepat pada kata itu, terhubung ke ubin sebelumnya dengan "
        "garis putus-putus, di bawah judul dengan katamu sendiri. Pertanyaan yang kamu ajukan tampil "
        "besar di tengah, lalu kamera bergerak turun dan ia naik menjadi judul. Di antara papan, "
        "kamu mengisi frame penuh: kamera mendekat perlahan padamu dan menggesermu ke kiri atau "
        "kanan supaya animasi mendarat di sisi lain. Bunyi lembut sederhana pada gerakannya. Tanpa "
        "caption."),
}


@dataclass(frozen=True)
class BuiltinStyle:
    handle: str
    name: str
    aspect: str
    format: str
    about: str
    about_id: str
    style_id: str
    version: str
    guidance: dict


def _captions(cap):
    """A hosted caption block: only `present` when hidden, else all six validated fields plus extras."""
    if type(cap) is not dict:
        return None
    if cap.get("present") is False:
        return {"present": False}
    out = {
        "present": True,
        "y_pct": cap.get("y_pct") if type(cap.get("y_pct")) in (int, float) else _DEFAULT_Y_PCT,
        "size_pct": cap.get("size_pct") if type(cap.get("size_pct")) in (int, float) else 4.4,
        "words_per_caption": cap.get("words_per_caption")
        if type(cap.get("words_per_caption")) is int and cap.get("words_per_caption") >= 1 else 1,
        "lines": cap.get("lines") if type(cap.get("lines")) is int and cap.get("lines") >= 1
        else cap.get("max_lines") if type(cap.get("max_lines")) is int and cap.get("max_lines") >= 1 else 1,
        "case": cap.get("case") if cap.get("case") in _CASES else "lower",
    }
    for key, value in cap.items():
        if key not in out and key not in ("max_lines",):
            out[key] = copy.deepcopy(value)
    return out


def hosted_guidance(raw):
    """Translate one preset style dict into cleaned hosted guidance (validated by guidance_dict)."""
    from .edits import guidance_dict

    guidance = {}
    captions = _captions(raw.get("captions"))
    if captions is not None:
        guidance["captions"] = captions
    if type(raw.get("pacing")) is dict:
        guidance["pacing"] = copy.deepcopy(raw["pacing"])
    for key in _BLOCKS:
        if key in raw and raw[key] is not None:
            guidance[key] = copy.deepcopy(raw[key])
    for key in ("format", "aspect"):
        if type(raw.get(key)) is str:
            guidance[key] = raw[key]
    return guidance_dict(guidance)


def _identity(handle, guidance):
    from .edits import canonical

    style_id = "style_" + hashlib.sha256(f"builtin:{handle}".encode()).hexdigest()[:32]
    version = hashlib.sha256(canonical(guidance).encode()).hexdigest()[:32]
    return style_id, version


def load():
    """Every shipped preset style, in the desktop editor's own order (sorted by handle)."""
    if not PRESETS.is_dir():
        return ()
    out = []
    for path in sorted(PRESETS.glob("*/style.json")):
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if type(raw) is not dict:
            continue
        handle = raw.get("handle") or path.parent.name
        name = raw.get("name")
        if type(handle) is not str or not _HANDLE.fullmatch(handle) or type(name) is not str or not name.strip():
            continue
        try:
            guidance = hosted_guidance(raw)
        except Exception:
            continue
        style_id, version = _identity(handle, guidance)
        out.append(BuiltinStyle(
            handle, name.strip(),
            raw.get("aspect") if type(raw.get("aspect")) is str else "",
            raw.get("format") if type(raw.get("format")) is str else "",
            raw.get("about") if type(raw.get("about")) is str else "",
            ABOUT_ID.get(handle, ""), style_id, version, guidance))
    return tuple(out)


def get(handle):
    if type(handle) is not str:
        return None
    return next((b for b in load() if b.handle == handle), None)


def public_view(builtin, *, added):
    """What the styles endpoint may show: identity and display copy, never guidance."""
    return {"handle": builtin.handle, "name": builtin.name, "aspect": builtin.aspect,
            "format": builtin.format, "about": builtin.about, "about_id": builtin.about_id,
            "style_id": builtin.style_id, "version": builtin.version, "added": bool(added)}

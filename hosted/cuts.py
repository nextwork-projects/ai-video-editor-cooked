"""Private cut review, revision-scoped corrections, and the publication contract."""
from __future__ import annotations

import hashlib
import hmac
import html
import json
import os
import re
import secrets
import subprocess
import tempfile
from bisect import bisect_right
from pathlib import Path

from .projects import STAGE_SETUP
from .uploads import CHUNK_BYTES, MAX_BYTES, PrivateLocalObjects

ID = re.compile(r"[0-9a-f]{32}")
DIGEST = re.compile(r"[0-9a-f]{64}")
SOURCE = re.compile(r"raw_([0-9a-f]{64})")
MAX_WORDS = 12000
MAX_DURATION = 1800
MAX_QUOTE_WORDS = 100
MAX_QUOTE_CHARS = 4000
PLAYBACK_SECONDS = 600
KINDS = frozenset(("retake", "false_start", "filler", "meta", "alt_hook", "manual"))
# The worker's pipeline stages, in order. The review surface names the current
# one so a creator can see what Kembar is doing instead of staring at a spinner.
PROGRESS_STEPS = ("transcribing", "choosing", "timeline", "rendering", "verifying")
PROVENANCE = frozenset(("engine_commit", "engine_sha256", "runtime", "ffmpeg", "ffprobe", "dependency_lock_sha256",
                        "asr_engine", "asr_model_sha256",
                        "asr_runtime", "editorial_provider", "editorial_model", "prompt_sha256", "settings",
                        "mirror"))
JOB_FIELDS = ("id", "project_id", "account", "program", "source", "style_pin", "parent", "attempt", "lease")
SETTINGS = {"pad": 0.1, "pause": None, "crf": 18, "max_short_side": 1080,
            "video": "libx264", "audio": "aac", "asr_language": "auto"}
MESSAGES = {
    "not_found": "This cut is not available.",
    "cut_not_allowed": "Your account is not currently admitted to start editing.",
    "not_ready": "Attach one valid source and pin a style before generating a cut.",
    "source_unavailable": "The source video is unavailable.",
    "source_too_long": "Choose a source video no longer than 30 minutes.",
    "multiple_audio_tracks": "Choose a source video with a single audio track.",
    "playback_expired": "This playback link expired. Refresh the draft to continue.",
    "queue_expired": "No worker picked up this cut in time. Submit it again.",
    "stale_revision": "This draft has changed. Reload the current draft and review it before trying again.",
    "cut_in_progress": "Wait for the current cut request to finish.",
    "edit_in_progress": "Wait for the current styling request to finish before changing the cut.",
    "cut_not_approved": "Approve the current draft before styling.",
    "overlapping_removal": "That restore would also keep audio from a neighboring removal that is still cut.",
    "unsafe_batch": "A cut would land inside speech. Try selecting a wider phrase that ends at a pause.",
    "unrestorable_span": "That span cannot be restored from this draft.",
    "ambiguous_correction": ('Use one exact quote, e.g. Keep “this line” or Hapus “kalimat ini”. '
                             'For repeated quotes, specify the occurrence. '
                             'To restore a removal or pause, use its displayed number.'),
    "no_speech": "We could not find usable speech in the video.",
    "provider_unavailable": "The editorial service is unavailable. Try again later.",
    "provider_decision_invalid": "The editorial service did not return a usable cut plan.",
    "processing_failed": ("The cut could not be finished. No new draft was published and your "
                          "previous draft is unchanged. Try again."),
    "attempts_exhausted": "Processing did not finish. Try again.",
    "no_change": "That correction did not change the cut.",
}


class CutError(Exception):
    """A named refusal. `detail` and `guidance` are short, index-only recovery text.

    They never carry media, transcript text, paths or credentials: only opaque
    ordinals and fixed sentences, so the error can travel to the review surface.
    """

    def __init__(self, code, *, detail=None, guidance=None):
        super().__init__(code)
        self.code = code
        self.message = MESSAGES[code] + (" " + detail if detail else "")
        self.guidance = guidance


def binding(job):
    return {"version": 1, "operation": "correction" if job["parent"] else "initial",
            **{key: job[key] for key in JOB_FIELDS}}


def verification_receipt(job, source_sha, source_fps, timeline, artifact):
    """Bind trusted verification to an exact job, source, frame grid, timeline and digest.

    The frame rate is part of the receipt so a correction cannot relax the edge
    tolerance by reporting a finer grid than the unchanged source and its parent.
    """
    evidence = [binding(job), source_sha, source_fps, timeline, artifact]
    digest = hashlib.sha256(json.dumps(evidence, sort_keys=True, allow_nan=False).encode()).hexdigest()
    return {"version": 1, "method": "cooked-speech-diff", "sha256": digest}


def file_digest(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        while chunk := stream.read(CHUNK_BYTES):
            digest.update(chunk)
    return digest.hexdigest()


def _text(value, limit=200):
    return type(value) is str and 0 < len(value.strip()) <= limit and not any(
        ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in value)


def _number(value, lower, upper):
    return type(value) in (float, int) and lower <= value <= upper


def _quote(text):
    return " ".join(text.casefold().strip().split()).strip(".,!?;:…")


def _canonical(text):
    """The cooked quote matcher's spoken tokens. Punctuation-only words have none."""
    folded = str(text).lower().replace("%", " percent ")
    return [token for token in re.sub(r"[^a-z0-9' ]+", " ", folded).split() if token]


def _refuse_keep(ranges, parent, change):
    """Refuse a source-time keep the engine cannot honestly apply, before queueing.

    Ranges are clamped to the unchanged source with `speech_ranges`. Removal names
    come from the displayed revision, not the post-restore plan, so the guidance
    points at the control the creator can actually see.
    """
    for start, end in ranges:
        if (not _number(start, 0, parent["source_s"])
                or not _number(end, start, parent["source_s"]) or end <= start):
            raise CutError("unrestorable_span",
                           detail="The selected gap has no measurable length in the source.",
                           guidance="Reload the current draft and choose another removal or pause.")
    removed = {i for span in parent["plan"] for i in range(span["first"], span["last"] + 1)}
    if "restore" in change:
        first, last = change["restore"]
        removed.difference_update(range(first, last + 1))
    numbers = {i: n for n, span in enumerate(parent["plan"], 1)
               for i in range(span["first"], span["last"] + 1)}
    for index in sorted(removed):
        c, d = speech_ranges(parent["fitted"], [index], parent["source_s"])[0]
        for start, end in ranges:
            if c < end and start < d:
                raise CutError("overlapping_removal",
                               detail=f"Removal {numbers[index]} would also be kept.",
                               guidance=f"Restore Removal {numbers[index]} first so both are kept, "
                                        "then request this again; or reload to keep the current cut.")


def _restoration_change(change, parent):
    """Refuse, before any job is queued, a restore the engine cannot honestly apply."""
    first, last = change["restore"]
    fitted = parent.get("fitted", parent["raw"])
    for index in range(first, last + 1):
        if not _canonical(parent["raw"][index]["text"]):
            raise CutError("unrestorable_span",
                           detail="The quoted span has no spoken word the editor can match.",
                           guidance="Quote a neighboring word, or use the numbered removal selector.")
        if fitted[index]["end"] <= fitted[index]["start"]:
            raise CutError("unrestorable_span",
                           detail=f"Word {index + 1} has no measurable length in the source.",
                           guidance="Reload the current draft and restore a longer word or the whole removal.")
    plan, _, _, _ = corrected_plan(parent, change)
    for span in plan:
        if (not _canonical(parent["raw"][span["first"]]["text"])
                or not _canonical(parent["raw"][span["last"]]["text"])):
            raise CutError("unrestorable_span",
                           detail="The remaining removal would begin or end with punctuation "
                                  "the editor cannot match.",
                           guidance="Restore the whole numbered removal instead of a single word, "
                                    "or reload the current draft.")
    _refuse_keep(speech_ranges(fitted, range(first, last + 1), parent["source_s"]), parent, change)
    return change


def correction_for(request, parent):
    """Resolve one supported request against the visible revision, before saving it."""
    if not _text(request, MAX_QUOTE_CHARS + 80) or not parent:
        raise CutError("ambiguous_correction")
    text = request.strip()
    removal = re.fullmatch(r"(?:restore removal|kembalikan potongan)\s+([1-9][0-9]{0,4})[.!]?",
                           text, re.IGNORECASE)
    if removal:
        index = int(removal[1]) - 1
        if not 0 <= index < len(parent["plan"]):
            raise CutError("ambiguous_correction")
        span = parent["plan"][index]
        return _restoration_change({"restore": [span["first"], span["last"]]}, parent)
    pause_selector = re.fullmatch(r"(?:restore pause|kembalikan jeda)\s+([1-9][0-9]{0,4})[.!]?",
                                  text, re.IGNORECASE)
    if pause_selector:
        ranges = {}
        projection(parent["fitted"], parent["timeline"], parent["source_s"], parent["plan"],
                   pause_ranges=ranges)
        selected = ranges.get(int(pause_selector[1]))
        if selected is None:
            raise CutError("ambiguous_correction")
        change = {"restore_pause": selected}
        _refuse_keep([selected], parent, change)
        return change
    flipped_now = bool(((parent.get("provenance") or {}).get("mirror") or {}).get("flipped", False))
    flip_words = {
        "flip": True, "flip this": True, "flip it": True, "flip video": True,
        "balik": True, "balikkan": True, "balik videonya": True, "cerminkan": True, "mirror": True,
        "unflip": False, "don't flip": False, "do not flip": False,
        "jangan dibalik": False, "jangan balik": False, "keep as is": False,
    }.get(text.casefold().rstrip(".!"))
    if flip_words is not None:
        if flip_words == flipped_now:
            raise CutError("no_change")
        return {"flip": flip_words}
    pacing = {
        "leave longer pauses": 0.6, "keep longer pauses": 0.6, "panjangkan jeda": 0.6,
        "biarkan jeda lebih panjang": 0.6, "tighten pauses": 0.12, "shorten pauses": 0.12,
        "pendekkan jeda": 0.12, "persingkat jeda": 0.12,
    }.get(text.casefold().rstrip(".!"))
    if pacing is not None:
        if parent["provenance"]["settings"]["pause"] == pacing:
            raise CutError("no_change")
        return {"pause": pacing}
    match = re.fullmatch(
        r'(?:please\s+|tolong\s+)?(keep|restore|put back|cut(?: out)?|remove|hapus|buang|potong|'
        r'kembalikan|pertahankan)\s+(?:"([^"]+)"|“([^”]+)”|\'([^\']+)\')'
        r'(?:\s+(?:occurrence|kemunculan)\s+([1-9][0-9]{0,3}))?[.!]?',
        text, re.IGNORECASE)
    if not match:
        raise CutError("ambiguous_correction")
    quote = next(part for part in match.groups()[1:4] if part is not None)
    hits = quote_hits(quote, parent["raw"])
    occurrence = int(match[5]) if match[5] else 1 if len(hits) == 1 else 0
    if not 1 <= occurrence <= len(hits):
        raise CutError("ambiguous_correction")
    first, last = hits[occurrence - 1]
    spans = parent["plan"]
    if match[1].casefold() in ("keep", "restore", "put back", "kembalikan", "pertahankan"):
        if not any(span["first"] <= first <= last <= span["last"] for span in spans):
            raise CutError("ambiguous_correction")
        return _restoration_change({"restore": [first, last]}, parent)
    if any(first <= span["last"] and span["first"] <= last for span in spans):
        raise CutError("ambiguous_correction")
    if any("unheard_s" in word for word in parent["raw"][first:last + 1]):
        raise CutError("ambiguous_correction")
    if len(" ".join(w["text"] for w in parent["raw"][first:last + 1])) > MAX_QUOTE_CHARS:
        raise CutError("ambiguous_correction")
    if last - first + 1 + sum(s["last"] - s["first"] + 1 for s in spans) >= len(parent["raw"]):
        raise CutError("ambiguous_correction")
    return {"cut": [first, last]}


def quote_hits(text, words):
    """Require verbatim text apart from case and surrounding sentence punctuation."""
    n = len(text.split())
    if not 0 < n <= MAX_QUOTE_WORDS or len(text) > MAX_QUOTE_CHARS:
        return []
    normalized = _quote(text)
    return [(i, i + n - 1) for i in range(len(words) - n + 1)
            if _quote(" ".join(w["text"] for w in words[i:i + n])) == normalized]


def batch_correction(selection, parent):
    """Validate exact source-word ordinals from the currently visible draft."""
    if not parent or type(selection) is not dict or set(selection) != {"cut", "restore"}:
        raise CutError("ambiguous_correction")
    size = len(parent["raw"])
    for indices in selection.values():
        if (type(indices) is not list or len(indices) > 512
                or any(type(i) is not int or not 0 <= i < size for i in indices)
                or len(indices) != len(set(indices))):
            raise CutError("ambiguous_correction")
    cuts, restores = set(selection["cut"]), set(selection["restore"])
    removed = {i for span in parent["plan"] for i in range(span["first"], span["last"] + 1)}
    if (not (cuts or restores) or cuts & removed or not restores <= removed
            or len((removed - restores) | cuts) >= size
            or any("unheard_s" in parent["raw"][i] or not _canonical(parent["raw"][i]["text"])
                   for i in cuts | restores)):
        raise CutError("ambiguous_correction")
    change = {"batch": {"cut": sorted(cuts), "restore": sorted(restores)}}
    plan, _, keeps, restored = corrected_plan(parent, change)
    if any(not _canonical(parent["raw"][i]["text"])
           for span in plan for i in (span["first"], span["last"])):
        raise CutError("unrestorable_span")
    protected = [*keeps, *speech_ranges(parent["fitted"], restored, parent["source_s"])]
    _refuse_keep(protected, {**parent, "plan": plan}, {})
    return change


def _word_runs(indices):
    runs = []
    for index in indices:
        if runs and runs[-1][1] + 1 == index:
            runs[-1][1] = index
        else:
            runs.append([index, index])
    return runs


def corrected_plan(parent, change):
    """Resolve one correction into the next immutable plan, pacing, keeps and restores."""
    plan = list(parent["plan"])
    pause = parent["provenance"]["settings"]["pause"]
    keeps = [list(pair) for pair in parent.get("keeps", [])]
    restored = set(parent.get("restored_words", []))

    def span(first, last, kind):
        return {"first": first, "last": last, "kind": kind,
                "quote": " ".join(w["text"] for w in parent["raw"][first:last + 1])}

    if "batch" in change:
        selected = change["batch"]
        keep_words = set(selected["restore"])
        restored.update(keep_words)
        restored.difference_update(selected["cut"])
        plan = [span(first, last, item["kind"]) for item in plan
                for first, last in _word_runs(i for i in range(item["first"], item["last"] + 1)
                                              if i not in keep_words)]
        for first, last in _word_runs(selected["cut"]):
            while first <= last:
                end = min(last, first + MAX_QUOTE_WORDS - 1)
                while end > first and len(span(first, end, "manual")["quote"]) > MAX_QUOTE_CHARS:
                    end -= 1
                plan.append(span(first, end, "manual"))
                first = end + 1
        if any(len(item["quote"]) > MAX_QUOTE_CHARS for item in plan):
            raise CutError("ambiguous_correction")
    elif "pause" in change:
        pause = change["pause"]
    elif "restore" in change:
        first, last = change["restore"]
        restored.update(range(first, last + 1))
        split = []
        for item in plan:
            if item["last"] < first or last < item["first"]:
                split.append(item)
                continue
            if item["first"] < first:
                split.append(span(item["first"], first - 1, item["kind"]))
            if last < item["last"]:
                split.append(span(last + 1, item["last"], item["kind"]))
        plan = split
    elif "restore_pause" in change:
        merged = []
        for start, end in sorted([*keeps, list(change["restore_pause"])]):
            if merged and start <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], end)
            else:
                merged.append([start, end])
        keeps = merged
    elif "cut" in change:
        first, last = change["cut"]
        plan.append(span(first, last, "manual"))
        restored.difference_update(range(first, last + 1))
    # A flip-only change leaves the plan untouched; the worker flips at render.
    return sorted(plan, key=lambda s: s["first"]), pause, keeps, sorted(restored)


def speech_ranges(words, indices, duration):
    """Fitted label pairs clamped to the unchanged source, never caller-supplied times."""
    return [(max(0.0, min(words[i]["start"], duration)), max(0.0, min(words[i]["end"], duration)))
            for i in indices]


def projection(words, timeline, duration, plan, *, pause_ranges=None):
    """Map raw-order speech to the cut; gaps shortened in the cut are text, too."""
    offsets = [0.0]
    for span in timeline:
        offsets.append(offsets[-1] + span[1] - span[0])

    def overlaps(a, b, cursor):
        while cursor < len(timeline) and timeline[cursor][1] < a:
            cursor += 1
        hits = []
        for i in range(cursor, len(timeline)):
            s, e = timeline[i]
            if s > b:
                break
            hits.append((max(0.0, min(b, e) - max(a, s)), i))
        return cursor, hits

    tokens, previous, cursor, pause_number = [], 0.0, 0, 0
    removals = {i: (s["kind"], n) for n, s in enumerate(plan, 1) for i in range(s["first"], s["last"] + 1)}

    def append_pause(start, end, cursor, *, internal=False):
        """Number every trimmed gap, but only offer gaps the renderer can emit.

        Ordinals are reserved even for hidden gaps so a selector from an older,
        already-open review can never silently point at a different pause.
        """
        nonlocal pause_number
        _, gaps = overlaps(start, end, cursor)
        trimmed = end - start - sum(overlap for overlap, _ in gaps)
        if trimmed < 0.05:
            return
        pause_number += 1
        end = min(end, duration)
        # A gap inside one removal, between two still-removed words, or against a
        # source boundary is not a selectable pause: keep ranges carve cuts but
        # cannot extend the timeline at either edge, so the engine drops it.
        if internal or start <= 0 or end >= duration or end <= start:
            return
        _, gaps = overlaps(start, end, cursor)
        trimmed = end - start - sum(overlap for overlap, _ in gaps)
        if trimmed < 0.05:
            return
        tokens.append({"kind": "pause", "seconds": round(trimmed, 3), "pause": pause_number})
        if pause_ranges is not None:
            pause_ranges[pause_number] = [start, end]

    for index, word in enumerate(words):
        a, b = word["start"], word["end"]
        if a > previous:
            append_pause(previous, a, cursor,
                         internal=index in removals and (index - 1) in removals)
        cursor, hits = overlaps(a, b, cursor)
        kept = hits and sum(overlap for overlap, _ in hits) >= min(0.1, (b - a) / 2)
        if kept:
            _, i = max(hits, key=lambda hit: hit[0])
            at = offsets[i] + max(0.0, a - timeline[i][0])
            end = offsets[i] + max(0.0, min(b, timeline[i][1]) - timeline[i][0])
            tokens.append({"kind": "retained", "text": word["text"], "time": round(at, 3), "end": round(end, 3)})
        else:
            reason, removal = removals.get(index, (None, None))
            tokens.append({"kind": "removed", "text": word["text"], "reason": reason, "removal": removal,
                           "source_time": round(a, 3)})
        previous = max(previous, b)
    if previous < duration:
        append_pause(previous, duration, cursor)
    return tokens


def media_duration(path):
    """Require one browser-playable video and one audio stream without secondary protocols."""
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-protocol_whitelist", "file", "-format_whitelist", "mov",
         "-show_entries", "format=duration,format_name:stream=codec_type,codec_name,width,height,pix_fmt",
         "-of", "json", str(path)], check=True, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, timeout=15, env={"PATH": os.environ.get("PATH", os.defpath)})
    value = json.loads(result.stdout)
    streams = value["streams"]
    video = next(s for s in streams if s["codec_type"] == "video")
    duration = float(value["format"]["duration"])
    if (len(streams) != 2 or video["codec_name"] != "h264" or video["pix_fmt"] != "yuv420p"
            or video["width"] <= 0 or video["height"] <= 0
            or not any(s["codec_type"] == "audio" and s["codec_name"] == "aac" for s in streams)
            or "mp4" not in value["format"]["format_name"].split(",")
            or not _number(duration, 0.001, MAX_DURATION + 1)):
        raise CutError("processing_failed")
    return duration


def source_duration(path):
    """Probe only a finalized supported self-contained upload; never follow network media."""
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-protocol_whitelist", "file",
         "-format_whitelist", "mov,matroska,avi,flv,mpeg,mpegts,ogg",
         "-show_entries", "format=duration:stream=codec_type", "-of", "json", str(path)],
        check=True, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        timeout=15, env={"PATH": os.environ.get("PATH", os.defpath)})
    media = json.loads(result.stdout)
    value = float(media["format"]["duration"])
    if value > MAX_DURATION:
        raise CutError("source_too_long")
    audio = sum(stream["codec_type"] == "audio" for stream in media["streams"])
    if audio > 1:
        raise CutError("multiple_audio_tracks")
    if audio == 0:
        raise CutError("no_speech")
    if not _number(value, 0.001, MAX_DURATION):
        raise CutError("processing_failed")
    return value


def _valid_words(words, duration):
    if type(words) is not list or not 0 < len(words) <= MAX_WORDS:
        return False
    previous = 0
    for word in words:
        if (type(word) is not dict or not {"start", "end", "text", "type"} <= set(word)
                or set(word) - {"start", "end", "text", "type", "unheard_s"} or word["type"] != "word"
                or not _text(word["text"]) or len(word["text"].split()) != 1
                or not _number(word["start"], previous, duration + 0.1)
                or not _number(word["end"], word["start"], duration + 0.1)
                or ("unheard_s" in word and not _number(word["unheard_s"], 0, duration))):
            return False
        previous = word["start"]
    return True


def _verify_restorations(timeline, fps, ranges, *, speech=False):
    """Require continuous media coverage for every restored range.

    Only frame snapping at the outer edges is tolerated. A kept word or a kept
    pause may not silently disappear because a later rebuild re-trimmed it.
    """
    ends = [end for _, end in timeline]
    epsilon = 1 / fps + 0.000002
    for start, end in ranges:
        covered = start
        missing = 0.0
        for a, b in timeline[bisect_right(ends, start):]:
            if a >= end:
                break
            if covered == start:
                missing = max(0.0, a - start)
            if a > covered + (epsilon if covered == start else 0.000002):
                break
            covered = min(end, b)
            if covered == end:
                break
        loss = missing + end - covered
        limit = min((end - start) / 4, epsilon) if speech else 0.05
        if covered == start or end - covered > epsilon or loss >= limit:
            raise CutError("processing_failed")


def validate_manifest(job, parent, data):
    """Validate all fields including cross-artifact consistency. Never trust a worker projection."""
    if (set(data) - {"keeps", "restored_words", "splices_in_speech"} !=
            {"binding", "source_sha256", "source_s", "source_fps", "video_s", "raw", "fitted",
             "plan", "timeline", "provenance", "verification", "artifact"}
            or data["binding"] != binding(job)):
        raise CutError("processing_failed")
    source_s, video_s, fps = data["source_s"], data["video_s"], data["source_fps"]
    splices = data.get("splices_in_speech", [])
    raw, fitted, timeline, plan = (data[k] for k in ("raw", "fitted", "timeline", "plan"))
    keeps, restored = data.get("keeps", []), data.get("restored_words", [])
    provenance = data["provenance"]
    artifact = data["artifact"]
    valid = (_number(source_s, 0.001, MAX_DURATION) and _number(video_s, 0.001, source_s + 0.25)
             and _number(fps, 1, 300)
             and bool(DIGEST.fullmatch(data["source_sha256"]))
             and _valid_words(raw, source_s) and _valid_words(fitted, source_s)
             and [w["text"] for w in raw] == [w["text"] for w in fitted]
             and type(plan) is list and type(timeline) is list and 0 < len(timeline) <= MAX_WORDS
             and type(keeps) is list and all(type(pair) is list and len(pair) == 2
                                             and _number(pair[0], 0, source_s)
                                             and _number(pair[1], pair[0], source_s) for pair in keeps)
             and type(restored) is list and all(type(i) is int and 0 <= i < len(raw) for i in restored)
             and type(splices) is list and len(splices) <= 1024
             and all(_number(t, 0, source_s) for t in splices)
             and (set(provenance) == PROVENANCE or set(provenance) == PROVENANCE - {"mirror"})
             and set(artifact) == {"bytes", "sha256"} and type(artifact["bytes"]) is int
             and 0 < artifact["bytes"] <= MAX_BYTES and bool(DIGEST.fullmatch(artifact["sha256"])))
    if not valid or data["verification"] != verification_receipt(
            job, data["source_sha256"], fps, timeline, artifact):
        raise CutError("processing_failed")
    settings = provenance["settings"]
    pause = settings.get("pause")
    resolved = settings.get("resolved_pause")
    if (settings != {**SETTINGS, "pause": pause, "resolved_pause": resolved}
            or pause not in (None, 0.6, 0.12)
            or resolved not in ((0.15, 0.3) if pause is None else (pause,)) or
            any(not _text(provenance[k], 2000 if k == "asr_runtime" else 200)
                for k in PROVENANCE - {"settings", "mirror"}) or
            not re.fullmatch(r"[0-9a-f]{40}", provenance["engine_commit"]) or
            any(not DIGEST.fullmatch(provenance[k]) for k in
                ("engine_sha256", "asr_model_sha256", "prompt_sha256", "dependency_lock_sha256"))
            or provenance["asr_engine"] != "whisper"):
        raise CutError("processing_failed")
    mirror = provenance.get("mirror")
    if mirror is not None and not (type(mirror) is dict
                                   and type(mirror.get("suspected")) is bool
                                   and type(mirror.get("flipped")) is bool
                                   and set(mirror) <= {"suspected", "flipped", "plain", "flipped_score", "why"}
                                   and all(_number(mirror[k], 0, 1e9)
                                           for k in ("plain", "flipped_score") if k in mirror)
                                   and ("why" not in mirror or _text(mirror["why"], 200))):
        raise CutError("processing_failed")
    previous = -1
    for span in plan:
        if (set(span) != {"first", "last", "kind", "quote"}
                or type(span["first"]) is not int or type(span["last"]) is not int
                or not previous < span["first"] <= span["last"] < len(raw)
                or span["last"] - span["first"] >= MAX_QUOTE_WORDS or span["kind"] not in KINDS
                or len(span["quote"]) > MAX_QUOTE_CHARS
                or span["quote"] != " ".join(w["text"] for w in raw[span["first"]:span["last"] + 1])):
            raise CutError("processing_failed")
        previous = span["last"]
    if parent:
        change = json.loads(job["correction"])
        expected, expected_pause, expected_keeps, expected_restored = corrected_plan(parent, change)
        if (data["source_sha256"] != parent["source_sha256"] or raw != parent["raw"]
                or fitted != parent["fitted"] or fps != parent["source_fps"]
                or any(provenance[k] != parent["provenance"][k] for k in
                       ("asr_model_sha256", "editorial_provider", "editorial_model", "prompt_sha256"))
                or plan != expected or pause != expected_pause or keeps != expected_keeps
                or restored != expected_restored):
            raise CutError("processing_failed")
        parent_flipped = bool(((parent.get("provenance") or {}).get("mirror") or {}).get("flipped", False))
        expected_flipped = change.get("flip", parent_flipped) if isinstance(change, dict) else parent_flipped
        if bool((provenance.get("mirror") or {}).get("flipped", False)) != bool(expected_flipped):
            raise CutError("processing_failed")
        if timeline == parent["timeline"] and not (isinstance(change, dict)
                                                   and change.get("flip") is not None
                                                   and bool(change["flip"]) != parent_flipped):
            raise CutError("no_change")
    elif (pause is not None or keeps != [] or restored != []
          or any(s["kind"] == "manual" for s in plan)):
        raise CutError("processing_failed")
    previous = 0.0
    for interval in timeline:
        if (type(interval) is not list or len(interval) != 2
                or not _number(interval[0], previous, source_s)
                or not _number(interval[1], interval[0] + 0.000001, source_s + 1 / fps)
                or any(abs(round(t * fps) - t * fps) > 0.001 for t in interval)):
            raise CutError("processing_failed")
        previous = interval[1]
    if abs(sum(b - a for a, b in timeline) - video_s) > 0.25:
        raise CutError("processing_failed")
    _verify_restorations(timeline, fps, keeps)
    _verify_restorations(timeline, fps, speech_ranges(fitted, restored, source_s), speech=True)
    tokens = projection(fitted, timeline, source_s, plan)
    speech = [t for t in tokens if t["kind"] != "pause"]
    removed = {i for s in plan for i in range(s["first"], s["last"] + 1)}
    projected_removed = {i for i, t in enumerate(speech) if t["kind"] == "removed"}
    # Every planned removal must really be out of the timeline. The converse is
    # not required: a kept word whose label only grazes a kept span (ASR labels
    # stretch into the pauses around the audible onset) can project as removed
    # with no plan span behind it, while the render audibly keeps it -- the
    # re-transcription, not the label overlap, is the judge for that edge.
    if (len(speech) != len(raw) or not removed <= projected_removed
            or len(removed) == len(raw)):
        raise CutError("processing_failed")
    return tokens


def vtt_timestamp(seconds):
    ms = round(seconds * 1000)
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02}.{ms % 1000:03}"


def captions_for(tokens, duration):
    lines = ["WEBVTT", ""]
    words = sorted((t for t in tokens if t["kind"] == "retained"), key=lambda t: t["time"])
    i = 0
    while i < len(words):
        start = words[i]["time"]
        j = i + 1
        while (j < len(words) and j - i < 7 and words[j]["time"] - start < 2.5
               and not words[j - 1]["text"].endswith((".", "!", "?"))
               and words[j]["time"] - words[j - 1]["end"] < 0.65):
            j += 1
        end = min(words[j]["time"] if j < len(words) else duration,
                  duration, max(start + 0.25, words[j - 1]["end"]))
        if end > start:
            lines.extend((f"{vtt_timestamp(start)} --> {vtt_timestamp(end)}",
                          html.escape(" ".join(w["text"] for w in words[i:j]), quote=False), ""))
        i = j
    return "\n".join(lines) + "\n"


class Cuts:
    def __init__(self, projects, admission, state_dir, *, store, playback_secret):
        self.projects = projects
        self.admission = admission
        self.store = store
        self._state_dir = state_dir
        self._playback_secret = playback_secret
        self.sources = PrivateLocalObjects(state_dir / "objects")
        self.videos = PrivateLocalObjects(state_dir / "cut-objects")

    def workspace(self):
        return tempfile.TemporaryDirectory(prefix="cut-attempt-", dir=self._state_dir)

    def _scope(self, principal, project_id):
        project = self.projects.open(principal, project_id)
        return project.account, project.program, project.id

    def source_path(self, source):
        match = SOURCE.fullmatch(source or "")
        if match is None:
            raise CutError("not_ready")
        try:
            path = self.sources.finalized_path(match[1])
            if path.stat().st_size > MAX_BYTES:
                raise CutError("source_unavailable")
            return path
        except OSError:
            raise CutError("source_unavailable") from None

    def request(self, principal, project_id, revision=None, text=None):
        scope = self._scope(principal, project_id)
        if not self.admission.evaluate(principal).allowed:
            raise CutError("cut_not_allowed")
        if ((revision is None) != (text is None)
                or (revision is not None and (not isinstance(revision, str) or not ID.fullmatch(revision)))):
            raise CutError("ambiguous_correction")
        return self.store.request(scope, revision, lambda parent: correction_for(text, parent), self.source_path)

    def batch(self, principal, project_id, revision, selection):
        scope = self._scope(principal, project_id)
        if not self.admission.evaluate(principal).allowed:
            raise CutError("cut_not_allowed")
        if not isinstance(revision, str) or not ID.fullmatch(revision):
            raise CutError("ambiguous_correction")
        return self.store.request(scope, revision, lambda parent: batch_correction(selection, parent),
                                  self.source_path)

    def history(self, principal, project_id, *, before=None):
        scope = self._scope(principal, project_id)
        return {"drafts": [{**row, "playback": self._playback_grant(scope, row["id"])}
                           for row in self.store.history(scope, before=before)]}

    def status(self, principal, project_id):
        scope = self._scope(principal, project_id)
        manifest, job, stage, ready, edit_busy, approval = self.store.status(scope)
        no_change = bool(job and job["state"] == "failed" and job["error"] == "no_change")
        mirror = ((manifest or {}).get("provenance") or {}).get("mirror") or {}
        return {
            "stage": stage, "can_start": stage == STAGE_SETUP and ready,
            "mirror_suspected": bool(mirror.get("suspected")), "flipped": bool(mirror.get("flipped")),
            "can_correct": bool(manifest and stage in ("cut_review", "edit_review") and not edit_busy
                                and not (job and job["state"] in ("queued", "running"))),
            "edit_in_progress": edit_busy,
            "state": "no_change" if no_change else job["state"] if job else "idle",
            "progress": ((job or {}).get("progress") if job and job["state"] == "running"
                         and (job or {}).get("progress") in PROGRESS_STEPS else None),
            "error": MESSAGES.get(job["error"]) if job and job["state"] == "failed" and not no_change else None,
            "review": None if manifest is None else {
                "id": manifest["id"], "duration": manifest["video_s"], "source_duration": manifest["source_s"],
                # Pre-upgrade manifests have no restoration state; re-project them
                # so numbered pause selectors stay available without mutating them.
                "segments": [round(float(end) - float(start), 3)
                             for start, end in manifest["timeline"]] if "timeline" in manifest else [],
                "tokens": (manifest["tokens"] if "restored_words" in manifest else
                           projection(manifest["fitted"], manifest["timeline"], manifest["source_s"],
                                      manifest["plan"])),
                "playback": self._playback_grant(scope, manifest["id"]),
                "approval": approval,
                # Joins that landed at a word boundary inside speech: audible at most
                # as a click, worth a listen, never a reason to withhold the draft.
                "splices_in_speech": manifest.get("splices_in_speech", []),
            },
        }

    def approve(self, principal, project_id, revision):
        return self.store.approve(self._scope(principal, project_id), self._exact_revision(revision))

    def styling_eligibility(self, principal, project_id, revision):
        return self.store.styling_eligibility(self._scope(principal, project_id), self._exact_revision(revision))

    @staticmethod
    def _exact_revision(revision):
        if not isinstance(revision, str) or not ID.fullmatch(revision):
            raise CutError("stale_revision")
        return revision

    def _signature(self, scope, revision, expires):
        payload = json.dumps(["cut-playback-v1", scope, revision, expires]).encode()
        return hmac.new(self._playback_secret, payload, hashlib.sha256).hexdigest()

    def _playback_grant(self, scope, revision):
        expires = int(self.store.clock()) + PLAYBACK_SECONDS
        return f"{expires}.{self._signature(scope, revision, expires)}"

    def playback_manifest(self, principal, project_id, revision, grant):
        scope = self._scope(principal, project_id)
        match = re.fullmatch(r"([0-9]{1,14})\.([a-f0-9]{64})", grant or "")
        if not match or not hmac.compare_digest(match[2], self._signature(scope, revision, int(match[1]))):
            raise CutError("not_found")
        if int(match[1]) <= self.store.clock():
            raise CutError("playback_expired")
        manifest = self.store.revision(scope, revision)
        if manifest is None:
            raise CutError("not_found")
        return manifest

    def playback(self, principal, project_id, revision, grant):
        manifest = self.playback_manifest(principal, project_id, revision, grant)
        try:
            stream = self.videos.finalized_path(manifest["artifact"]["key"]).open("rb")
        except OSError:
            raise CutError("not_found") from None
        if os.fstat(stream.fileno()).st_size != manifest["artifact"]["bytes"]:
            stream.close()
            raise CutError("not_found")
        return stream, manifest["artifact"]["bytes"]

    def captions(self, principal, project_id, revision, grant):
        manifest = self.playback_manifest(principal, project_id, revision, grant)
        return captions_for(manifest["tokens"], manifest["video_s"])

    def publish(self, job, data, video):
        current, parent = self.store.work_input(job)
        if not current:
            return False
        try:
            if (job["parent"] is not None) != (parent is not None):
                raise CutError("processing_failed")
            tokens = validate_manifest(job, parent, data)
            source = self.source_path(job["source"])
            if (data["source_sha256"] != file_digest(source)
                    or abs(source_duration(source) - data["source_s"]) > 0.001):
                raise CutError("processing_failed")
        except (TypeError, AttributeError, KeyError, ValueError, OverflowError, StopIteration,
                OSError, subprocess.SubprocessError):
            raise CutError("processing_failed") from None
        key, revision = secrets.token_hex(32), secrets.token_hex(16)
        digest, size = hashlib.sha256(), 0
        try:
            with self.videos.create(key) as target, Path(video).open("rb") as source:
                while chunk := source.read(CHUNK_BYTES):
                    size += len(chunk)
                    if size > MAX_BYTES:
                        raise CutError("processing_failed")
                    digest.update(chunk)
                    target.write(chunk)
                target.flush()
                os.fsync(target.fileno())
            if size != data["artifact"]["bytes"] or digest.hexdigest() != data["artifact"]["sha256"]:
                raise CutError("processing_failed")
            if abs(media_duration(self.videos.staged_path(key)) - data["video_s"]) > 0.001:
                raise CutError("processing_failed")
            self.videos.finalize(key)
            fd = os.open(self.videos.finalized_path(key).parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        except Exception:
            self.videos.remove(key)
            raise
        manifest = {**data, "id": revision, "tokens": tokens, "artifact": {**data["artifact"], "key": key}}
        # Preserve the object if the commit outcome is uncertain. No raw object route exists.
        if not self.store.publish(job, manifest):
            self.videos.remove(key)
            return False
        return True

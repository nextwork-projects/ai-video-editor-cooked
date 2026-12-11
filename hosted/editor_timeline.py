"""Small, path-free view of the approved render plan and validated overlay geometry."""
from __future__ import annotations

import hashlib
import json
import math

MIN_OVERLAY_SECONDS = 1.2


def _number(value):
    return type(value) is int or (type(value) is float and math.isfinite(value))


def valid_box(box):
    if type(box) is not list or len(box) != 4 or not all(_number(v) for v in box):
        return False
    x, y, w, h = box
    return 0 <= x and 0 <= y and 1 <= w and 1 <= h and x + w <= 100.01 and y + h <= 100.01


def card_id(card):
    # Immutable identity across rebuilding the same card with a different box.
    identity = [card.get("trigger_word"), card.get("start"), card.get("end"),
                (card.get("anim") or {}).get("type"), card.get("format"), card.get("layout"), card.get("lane")]
    return hashlib.sha256(json.dumps(identity, ensure_ascii=False).encode()).hexdigest()


def timeline_from_plan(plan):
    from .editor_scene import SCENE_KEY, supports_plan

    duration = plan["durationInFrames"] / plan["fps"]
    lanes = {}

    def segment(item):
        start, end = item.get("start"), item.get("end")
        if _number(start) and _number(end) and 0 <= start < end:
            start, end = round(start, 3), round(min(end, duration), 3)
            if start < end:
                return {"start": start, "end": end}
        return None

    for name, entries in (("captions", plan["captions"]["chunks"]), ("zooms", plan.get("zooms", []))):
        lanes[name] = [part for item in entries[:2400] if (part := segment(item))]
    lanes["text"] = [{**part, "label": item["text"][:120]} for item in (plan.get("texts") or [])[:300]
                     if type(item.get("text")) is str and (part := segment(item))]
    lanes["audio"] = [{**part, "label": item["src"].rsplit("/", 1)[-1].removesuffix(".wav")}
                      for item in (plan.get("sfx") or [])[:600]
                      if type(item.get("src")) is str and _number(item.get("t")) and (part := segment(
                          {"start": item["t"], "end": item["t"] + 0.35}))]
    cards = []
    overlay = (plan.get("layout") or {}).get("mode", "overlay") == "overlay"
    for index, card in enumerate(plan.get("cards", [])[:600]):
        if part := segment(card):
            kind = (card.get("anim") or {}).get("type") or card.get("format") or "card"
            box = card.get("box")
            editable = overlay and card.get("layout") in (None, "box") and card.get("lane") != "logo" \
                and card.get("layer") != "behind" and kind != "logo_cluster" and valid_box(box)
            cards.append({**part, "index": index, "id": card_id(card),
                          "kind": str(kind)[:32], "box": box if editable else None})
    style = plan["captions"].get("style") or {}
    captions = {key: style[key] for key in ("present", "style", "y_pct", "size_pct", "words_per_caption",
                "color", "highlight_color") if key in style}
    timeline = {"duration": duration, "lanes": {**lanes, "cards": cards},
                "options": {"captions": captions, "music": bool(plan.get("music"))}}
    if supports_plan(plan):
        timeline["footage"] = {"fps": plan["fps"], "source_duration": duration}
    if document := plan.get(SCENE_KEY):
        return scene_timeline(timeline, document)
    return timeline


def scene_timeline(timeline, document):
    footage = document["tracks"][0]["items"]
    timeline["duration"] = document["duration"]
    timeline["footage"]["clips"] = [{key: item[key] for key in ("start", "end", "in")} for item in footage]
    lanes = {name: [] for name in timeline["lanes"]}
    cards = {card["index"]: card for card in timeline["lanes"]["cards"]}
    width, height = document["width"], document["height"]
    for track in document["tracks"]:
        for item in track["items"]:
            part = {key: item[key] for key in ("start", "end")}
            kind = item["type"]
            if (card := cards.get(item.get("hostedCard"))) is not None:
                x, y, w, h = item["x"], item["y"], item["w"], item["h"]
                box = [(x - w / 2) / width * 100, (y - h / 2) / height * 100, w / width * 100, h / height * 100]
                lanes["cards"].append({**card, **part, "scene_item": item["id"],
                                       "box": [round(value, 3) for value in box] if card["box"] and valid_box(box) else None})
            elif kind == "text":
                lanes["text"].append({**part, "label": item["text"][:120]})
            elif kind == "audio":
                lanes["audio"].append({**part, "label": item["name"], "music": track["name"] == "Music"})
            elif kind == "captions":
                lanes["captions"].extend(scene_captions(item, footage))
            elif kind == "video" and item.get("keys", {}).get("scale"):
                keys = [item["start"] + key[0] for key in item["keys"]["scale"]]
                start, end = max(item["start"], min(keys)), min(item["end"], max(keys))
                if end > start:
                    lanes["zooms"].append({"start": start, "end": end})
    timeline["lanes"] = lanes
    timeline["scene"] = True
    return timeline


def scene_captions(item, footage):
    # Match SceneEdit's clipMap and chunksOf so the timeline only offers
    # caption words that the player still displays after a footage edit.
    asset = item.get("asset")
    clips = [clip for clip in footage if clip["asset"] == asset]

    def to_scene(time, end=False):
        if asset is None:
            return time
        for clip in clips:
            speed = clip.get("speed", 1)
            source_end = clip["in"] + (clip["end"] - clip["start"]) * speed
            if clip["in"] - 1e-6 <= time and (time <= source_end + 1e-6 if end else time < source_end):
                return clip["start"] + (time - clip["in"]) / speed
        return None

    groups = []
    pages = item.get("pages")
    per_page = max(1, item["style"].get("words_per_caption") or 3)
    for word in item["words"]:
        start = to_scene(word["start"])
        if start is None:
            continue
        end = to_scene(word["end"], end=True)
        if end is None or end < start:
            end = start + min(0.4, word["end"] - word["start"])
        previous = groups[-1][-1] if groups else None
        same_page = previous and (previous.get("p") == word.get("p") and start - previous["end"] < 0.5
                                  if pages is not None else len(groups[-1]) < per_page and start - previous["end"] < 0.6)
        mapped = {**word, "start": start, "end": end}
        if same_page:
            groups[-1].append(mapped)
        else:
            groups.append([mapped])
    for index, group in enumerate(groups):
        start, end = group[0]["start"], group[-1]["end"]
        page = group[0].get("p", -1)
        if pages and 0 <= page < len(pages):
            first = to_scene(pages[page]["start"])
            last = to_scene(pages[page]["end"], end=True)
            if first is not None:
                start = min(start, first)
            if last is not None:
                end = max(end, last)
        if index + 1 < len(groups):
            end = min(end, groups[index + 1][0]["start"])
        if end > start:
            yield {"start": start, "end": end, "label": " ".join(word["w"] for word in group)}


def overlay_change(card, width, top, center=None):
    if not card.get("box") or not _number(width) or not _number(top) or (center is not None and not _number(center)):
        return None
    x, y, w, h = card["box"]
    center = x + w / 2 if center is None else center
    if (width, top) == (w, y) and abs(center - (x + w / 2)) < 0.001:
        return {"index": card["index"], "id": card["id"], "box": card["box"]}
    if not 8 <= width <= 87:
        return None
    height = round(h * width / w, 3)
    box = [round(center - width / 2, 3), round(top, 3), round(width, 3), height]
    if not valid_box(box) or box[1] < 7.9 or box[1] + height > 85.4:
        return None
    return {"index": card["index"], "id": card["id"], "box": box}


def valid_overlay(change):
    fields = {"index", "id", "box"}
    return (type(change) is dict and set(change) in (fields, fields | {"start", "end"})
            and type(change["index"]) is int and 0 <= change["index"] < 600
            and isinstance(change["id"], str) and len(change["id"]) == 64 and valid_box(change["box"])
            and ("start" not in change or valid_overlay_timing(change["start"], change["end"])))


def valid_overlay_timing(start, end):
    return (_number(start) and _number(end) and 0 <= start < end
            and end - start >= MIN_OVERLAY_SECONDS - 1e-6)


def overlay_items(guidance):
    """Older revisions saved one overlay; the workspace can commit a set together."""
    items = guidance.get("items") if isinstance(guidance, dict) and set(guidance) == {"items"} else [guidance]
    if (not isinstance(items, list) or not 1 <= len(items) <= 50 or
            not all(valid_overlay(item) for item in items) or
            len({item["index"] for item in items}) != len(items)):
        return []
    return items

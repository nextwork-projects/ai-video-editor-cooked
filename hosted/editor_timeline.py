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
    return {"duration": duration, "lanes": {**lanes, "cards": cards}}


def overlay_change(card, width, top):
    if not card.get("box") or not _number(width) or not _number(top):
        return None
    x, y, w, h = card["box"]
    if (width, top) == (w, y):
        return {"index": card["index"], "id": card["id"], "box": card["box"]}
    if not 8 <= width <= 87:
        return None
    height = round(h * width / w, 3)
    box = [round(x + (w - width) / 2, 3), round(top, 3), round(width, 3), height]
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

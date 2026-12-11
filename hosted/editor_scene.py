"""Adapt the hosted cut to Cooked Scene without accepting client assets or scene data."""
from importlib import import_module

from .edits import EditError, _number

ACTION = "editor_clip"
SCENE_KEY = "hostedScene"
SCENE_ACTIONS = frozenset((ACTION, "overlay_layout", "editor_text", "editor_sound"))


def clip_values(values):
    keys = {"index", "op"}
    if (type(values) is not dict or type(values.get("index")) is not int
            or not 0 <= values["index"] < 10000):
        raise EditError("editor_option_invalid")
    op = values.get("op")
    if op == "split" and set(values) == keys | {"time"} and _number(values["time"], 0, 1800):
        return
    if (op == "trim" and set(values) == keys | {"edge", "by"} and values["edge"] in ("start", "end")
            and _number(values["by"], -1800, 1800) and values["by"] != 0):
        return
    if op == "remove" and set(values) == keys:
        return
    raise EditError("editor_option_invalid")


def supports_plan(plan):
    return ((plan.get("layout") or {}).get("mode") not in ("split", "board")
            and not plan.get("cover") and not plan.get("cutouts"))


def clips_from_cut(spans, fps, duration):
    """Convert source span lengths to the concatenated approved cut's clock."""
    ends = []
    offset = 0
    for start, end in spans:
        offset += end - start
        edge = min(duration, round(offset * fps) / fps)
        if edge > (ends[-1] if ends else 0):
            ends.append(edge)
    if not ends:
        ends = [duration]
    elif len(ends) > 1 and duration - ends[-2] < 1 / fps:
        ends.pop()
    ends[-1] = duration
    return [{"start": start, "end": end, "in": start}
            for start, end in zip([0, *ends], ends)]


def validate_clip(values, clips, fps, source_duration):
    clip_values(values)
    index, op = values["index"], values["op"]
    if index >= len(clips):
        raise EditError("editor_option_invalid")
    clip = clips[index]
    length = clip["end"] - clip["start"]
    previous = clips[index - 1] if index else None
    lower = previous["in"] + previous["end"] - previous["start"] if previous else 0
    upper = clips[index + 1]["in"] if index + 1 < len(clips) else source_duration
    frame = 1 / fps
    epsilon = 1e-5
    if op == "remove":
        valid = len(clips) > 1
    elif op == "split":
        valid = clip["start"] + frame - epsilon <= values["time"] <= clip["end"] - frame + epsilon
    elif values["edge"] == "start":
        valid = length - values["by"] >= frame - epsilon and clip["in"] + values["by"] >= lower - epsilon
    else:
        valid = (length + values["by"] >= frame - epsilon
                 and clip["in"] + length + values["by"] <= upper + epsilon)
    if not valid:
        raise EditError("editor_option_invalid")


def build_scene(directory, plan, cut_manifest, operations):
    scene = import_module("plugins.ai-editor.lib.ai_editor.scene")
    if not supports_plan(plan):
        raise EditError("unsupported_revision")
    duration = plan["durationInFrames"] / plan["fps"]
    # The hosted cut already has the approved crop, timing and mirror treatment.
    # Model its individual spans as clips on this asset so none of that is lost.
    clips = clips_from_cut(cut_manifest.get("timeline") or [], plan["fps"], duration)
    spans = [{"start": clip["in"], "end": clip["in"] + clip["end"] - clip["start"]} for clip in clips]
    decisions = directory / "decisions.json"
    report = directory / "report.json"
    original = decisions.read_bytes() if decisions.is_file() else None
    original_report = report.read_bytes() if report.is_file() else None
    try:
        scene.jsave(decisions, spans)
        scene.jsave(report, {"source": plan["video"]})
        document = scene.from_plan(directory, plan, proxies=False, frame_it=False)
    except scene.SceneError:
        raise EditError("processing_failed") from None
    finally:
        if original is None:
            decisions.unlink(missing_ok=True)
        else:
            decisions.write_bytes(original)
        if original_report is None:
            report.unlink(missing_ok=True)
        else:
            report.write_bytes(original_report)
    # from_plan emits one item per card in lane, z and time order.
    from .editor_timeline import card_id

    cards = plan.get("cards") or []
    indexes = sorted(range(len(cards)), key=lambda i: (cards[i].get("z") or 0,
                     cards[i].get("lane") or "", cards[i]["start"]))
    tracks = [track for track in document["tracks"][1:]
              if track["name"] == "Cards" or track["name"].startswith("Cards ")]
    for index, item in zip(indexes, (item for track in tracks for item in track["items"])):
        item["hostedCard"] = index
        item["hostedCardId"] = card_id(cards[index])
    for operation in operations:
        try:
            document = apply_operation(scene, directory, document, operation, duration)
        except scene.SceneError:
            raise EditError("processing_failed") from None
    return document


def apply_operation(scene, directory, document, operation, source_duration):
    action, values = operation["action"], operation["guidance"]
    if action == ACTION:
        clips = document["tracks"][0]["items"]
        validate_clip(values, clips, document["fps"], source_duration)
        old_end = max(clip["end"] for clip in clips)
        bed_items = [item["id"] for track in document["tracks"]
                     if track["kind"] == "captions" or track["name"] == "Music"
                     for item in track["items"] if item["start"] == 0 and abs(item["end"] - old_end) < 1e-5]
        op = {"op": values["op"], "item": clips[values["index"]]["id"]}
        if "time" in values:
            op["t"] = values["time"]
        if "edge" in values:
            op.update(edge=values["edge"], by=values["by"])
        document = scene.apply(document, [op])
        end = max(clip["end"] for clip in document["tracks"][0]["items"])
        if end != old_end and bed_items:
            document = scene.apply(document, [{"op": "set", "item": item, "props": {"end": end}} for item in bed_items])
        return document
    if action == "overlay_layout":
        from .editor_timeline import overlay_items
        by_id = {item["hostedCardId"]: item for track in document["tracks"] for item in track["items"]
                 if "hostedCardId" in item}
        ops = []
        for change in overlay_items(values):
            item = by_id.get(change["id"])
            if item is None:
                # A later restyle removed this card.
                continue
            props = overlay_props(document, change)
            ops.append({"op": "set", "item": item["id"], "props": props})
        return scene.apply(document, ops)
    if action == "editor_text":
        start = values["time"]
        text = {"kind": "label", "text": values["text"].strip(), "style": values["look"],
                "start": start, "end": min(document["duration"], start + values["duration"]),
                "size_pct": values["size_pct"], "x_pct": 50, "y_pct": values["y_pct"],
                "width_pct": 84, "color": "#FFFFFF"}
        for item in scene.text_items(text, document["width"], document["height"]):
            track, ops = scene.lane(document, "text", item["start"], item["end"])
            document = scene.apply(document, [*ops, {"op": "add", "track": track, "item": item}])
        return document
    if action == "editor_sound":
        import sfx

        sfx.kit(directory)
        src = directory / ".sfx" / f"{values['cue']}.wav"
        start = values["time"]
        end = min(document["duration"], start + scene.probe(src)["duration"])
        ops = scene.add_op(directory, document, "audio", start, end, src=src, extra={"name": values["cue"]})
        return scene.apply(document, ops, edit=directory)
    raise EditError("unsupported_revision")


def overlay_props(document, change):
    x, y, w, h = change["box"]
    width, height = document["width"], document["height"]
    props = {"x": (x + w / 2) * width / 100, "y": (y + h / 2) * height / 100,
             "w": w * width / 100, "h": h * height / 100}
    if "start" in change:
        props.update(start=change["start"], end=change["end"])
    return props

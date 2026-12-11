"""Local learning and explicit preference saves from verified edit corrections."""
from __future__ import annotations

import copy
import json
import re
from types import SimpleNamespace

from .edits import ID, DIGEST, EditError, canonical, guidance_dict, guidance_for_operations, resolve_action
from .editor_options import EDITOR_ACTIONS, EDITOR_MODEL, operation

VERSION = 1
CONFIG = {"version": VERSION, "analyzer": "local-effective-settings-v1", "max_changes": 200}
MESSAGES = {
    "not_found": "This learning review is not available.",
    "stale_source": "The cut, edit or approval changed. Review the current edit before retrying.",
    "catalog_unavailable": "The named style could not be confirmed. Reload saved styles, then retry.",
    "invalid_evidence": "The applied changes could not be verified. Continue without saving or retry.",
    "invalid_result": "The learning result could not be verified. Retry or continue without saving.",
    "analysis_failed": "Learning did not finish. Retry or continue without saving.",
    "queue_expired": "Learning did not start in time. Retry or continue without saving.",
    "attempts_exhausted": "Learning did not finish in time. Retry or continue without saving.",
    "not_retryable": "Wait for learning to finish before retrying.",
    "proposal_invalid": "Review a current proposal with reusable changes before continuing.",
    "style_conflict": "This style has a newer approved version. A new review is required; nothing was saved.",
}


class LearningError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code, self.message = code, MESSAGES[code]


def _require(condition):
    if not condition:
        raise LearningError("invalid_evidence")


def _id(value):
    return type(value) is str and ID.fullmatch(value) is not None


def _digest(value):
    return type(value) is str and DIGEST.fullmatch(value) is not None


def _text(value, limit):
    return (type(value) is str and 0 < len(value.strip()) <= limit
            and not any(ord(c) < 32 for c in value))


def validate_detail(value):
    _require(type(value) is dict and set(value) == {"captions", "visuals", "music", "sound"})
    cap, vis = value["captions"], value["visuals"]
    _require(type(cap) is dict and set(cap) == {"present", "size_pct", "words_per_caption"})
    _require(type(cap["present"]) is bool)
    _require(cap["size_pct"] is None or type(cap["size_pct"]) in (int, float)
             and 0 < cap["size_pct"] <= 100)
    _require(cap["words_per_caption"] is None or type(cap["words_per_caption"]) is int
             and 1 <= cap["words_per_caption"] <= 2 ** 53 - 1)
    _require(cap["present"] or cap["size_pct"] is None and cap["words_per_caption"] is None)
    _require(type(vis) is dict and set(vis) == {"zooms", "cards"})
    _require(all(type(n) is int and 0 <= n <= 10 ** 9 for n in vis.values()))
    _require(type(value["music"]) is str and value["music"] in ("on", "off"))
    _require(type(value["sound"]) is str and value["sound"] in ("on", "off"))
    return value


def validate_evidence(value):
    """Validate nested types and every effective transition, including excluded operations."""
    try:
        _require(type(value) is dict and set(value) == {
            "version", "initial_revision", "baseline", "final", "initial_guidance", "changes",
            "instructions_excluded", "style", "manifest_digests"})
        _require(type(value["version"]) is int and value["version"] == VERSION)
        _require(_id(value["initial_revision"]) and type(value["instructions_excluded"]) is bool)
        style = value["style"]
        _require(type(style) is dict and set(style) == {"id", "name", "base_version", "guidance_digest"})
        _require(_text(style["id"], 200) and _text(style["name"], 100)
                 and _text(style["base_version"], 200) and _digest(style["guidance_digest"]))
        current = copy.deepcopy(validate_detail(value["baseline"]))
        validate_detail(value["final"])
        guidance = guidance_dict(value["initial_guidance"])
        _require(canonical({"style_id": style["id"], "version": style["base_version"],
                            "guidance": guidance}) == style["guidance_digest"])
        changes = value["changes"]
        _require(type(changes) is list and len(changes) <= CONFIG["max_changes"])
        _require(type(value["manifest_digests"]) is dict
                 and len(value["manifest_digests"]) == len(changes) + 1
                 and all(_id(k) and _digest(v) for k, v in value["manifest_digests"].items()))
        parent, seen = value["initial_revision"], {value["initial_revision"]}
        for change in changes:
            _require(type(change) is dict and set(change) == {
                "revision", "parent", "request", "request_digest", "decision_digest", "model",
                "prompt_sha256", "operation"})
            _require(_id(change["revision"]) and change["revision"] not in seen
                     and change["parent"] == parent and _text(change["request"], 200)
                     and _text(change["model"], 120))
            _require(all(_digest(change[k]) for k in ("request_digest", "decision_digest", "prompt_sha256")))
            _require(canonical({"request": change["request"], "decision": change["decision_digest"],
                                "model": change["model"], "prompt_sha256": change["prompt_sha256"]})
                     == change["request_digest"])
            op = change["operation"]
            _require(type(op) is dict and set(op) == {"target", "action", "detail", "guidance"}
                     and type(op["action"]) is str and type(op["target"]) is str)
            validate_detail(op["detail"])
            _require(op["guidance"] is None or type(op["guidance"]) is dict)
            if op["action"] == "overlay_layout":
                from .editor_timeline import overlay_items
                _require(op["target"] == "visuals" and op["detail"] == current
                         and overlay_items(op["guidance"]) and change["model"] == "local-overlay-v1")
            elif op["action"] in EDITOR_ACTIONS:
                _require(change["model"] == EDITOR_MODEL)
                _require(op == operation(op["action"], op["guidance"], current, guidance))
                guidance = guidance_for_operations(guidance, [op])
            else:
                expected = resolve_action(SimpleNamespace(action=op["action"]), current, guidance)
                _require(op == expected)
                if op["guidance"] is not None:
                    guidance = guidance_dict(op["guidance"])
            current = copy.deepcopy(op["detail"])
            seen.add(change["revision"])
            parent = change["revision"]
        _require(current == value["final"])
        _require(set(value["manifest_digests"]) == seen)
    except (EditError, TypeError, ValueError, KeyError, AttributeError, OverflowError, RecursionError):
        raise LearningError("invalid_evidence") from None
    return value


BIND_FIELDS = ("id", "account", "program", "project_id", "approval_id", "revision", "cut_revision",
               "style_id", "base_version", "style_pin", "generation", "evidence_digest",
               "config_digest", "attempt", "lease")


def binding(job):
    return {"version": VERSION, **{key: job[key] for key in BIND_FIELDS}}


def validate_request(request):
    try:
        _require(type(request) is dict and set(request) == {"version", "binding", "config", "evidence"})
        _require(type(request["version"]) is int and request["version"] == VERSION)
        bound = request["binding"]
        _require(type(bound) is dict and set(bound) == {"version", *BIND_FIELDS})
        _require(type(bound["version"]) is int and bound["version"] == VERSION)
        _require(all(_id(bound[k]) for k in ("id", "project_id", "approval_id", "revision", "cut_revision", "lease")))
        _require(all(_text(bound[k], 200) for k in ("account", "program", "style_id", "base_version")))
        _require(type(bound["generation"]) is int and bound["generation"] > 0
                 and type(bound["attempt"]) is int and 1 <= bound["attempt"] <= 3)
        _require(canonical(request["config"]) == canonical(CONFIG) == bound["config_digest"])
        evidence = validate_evidence(request["evidence"])
        _require(canonical(evidence) == bound["evidence_digest"])
        pin = json.loads(bound["style_pin"])
        _require(type(pin) is dict and pin.get("style_id") == bound["style_id"]
                 and pin.get("version") == bound["base_version"])
        _require(evidence["style"]["id"] == bound["style_id"]
                 and evidence["style"]["base_version"] == bound["base_version"])
        _require((evidence["changes"][-1]["revision"] if evidence["changes"]
                  else evidence["initial_revision"]) == bound["revision"])
    except (TypeError, ValueError, KeyError, AttributeError, OverflowError, RecursionError):
        raise LearningError("invalid_evidence") from None
    return request


VIDEO_ONLY = re.compile(
    r"\b(?:only\s+(?:for\s+)?(?:this|the\s+current)\s+(?:video|edit|clip)|"
    r"(?:this|current)\s+(?:video|edit|clip)\s+only|for\s+this\s+(?:video|edit|clip)|"
    r"don['’]?t\s+(?:save|learn|remember)|one[- ]off|(?:only|just)\s+(?:for\s+)?this\s+one|"
    r"(?:hanya|cuma|khusus)\s+(?:(?:untuk|di)\s+)?(?:video|edit|klip)(?:\s+ini)?|"
    r"(?:video|edit|klip)\s+ini\s+(?:saja|aja|doang)|(?:untuk|buat|di)\s+(?:video|edit|klip)\s+ini|"
    r"kali\s+ini\s+(?:saja|aja)|jangan\s+(?:simpan|ingat|pelajari))\b", re.I)
CONTENT_SPECIFIC = re.compile(
    r"\b(?:replace|swap|ganti|gantikan|logo|screenshot|tangkapan layar|brand|merek|"
    r"(?:this|that)\s+(?:song|track|image|photo)|lagu\s+(?:ini|itu)|foto\s+(?:ini|itu))\b"
    r"|\b(?:music|song|track|lagu|musik)\s+(?:by|from|called|named|berjudul|dari|yang)\b"
    r"|\b\d{1,2}:\d{2}\b|[\"“”]", re.I)
FIELDS = {"caption_size_up": "captions.size_pct", "caption_words_down": "captions.words_per_caption",
          "captions_hide": "captions.present", "zoom_off": "visuals.zooms",
          "cards_more": "visuals.cards", "cards_fewer": "visuals.cards",
          "music_on": "music", "music_off": "music", "sfx_on": "sound", "sfx_off": "sound"}


def _value(detail, field):
    for key in field.split("."):
        detail = detail[key]
    return detail


def _summary(field, before, after):
    return {"captions.size_pct": f"Change caption size from {before}% to {after}%.",
            "captions.words_per_caption": f"Change words per caption from {before} to {after}.",
            "captions.present": "Hide captions (they were shown).",
            "visuals.zooms": f"Change zooms from {before} to {after}.",
            "music": f"Change background music from {before} to {after}.",
            "sound": f"Change sound effects from {before} to {after}."}[field]


class LocalAnalyzer:
    """No network, models, local taste files or preference writes."""
    def analyze(self, request):
        validate_request(request)
        evidence = request["evidence"]
        by_field, exclusions, changes = {}, [], []
        for change in evidence["changes"]:
            field = FIELDS.get(change["operation"]["action"])
            if field:
                by_field.setdefault(field, []).append(change)
            else:
                exclusions.append({"reason": "content_specific", "summary": "Overlay placement stays with this video.",
                                   "evidence": [change["revision"]]})
            changes.append({"revision": change["revision"], "target": change["operation"]["target"],
                            "action": change["operation"]["action"]})
        candidates = []
        for field, contributing in by_field.items():
            refs = [c["revision"] for c in contributing]
            before, after = _value(evidence["baseline"], field), _value(evidence["final"], field)
            reason = None
            if any(VIDEO_ONLY.search(c["request"]) for c in contributing):
                reason, text = "current_video_only", "Kept for this video because the request limits its scope."
            elif any(CONTENT_SPECIFIC.search(c["request"]) for c in contributing):
                reason, text = "content_specific", "A content-specific choice stays with this video."
            elif before == after:
                reason, text = "net_reversal", "The final setting matches the original preview; there is no net preference."
            elif field == "visuals.cards":
                reason, text = "content_count", "Card counts depend on this video's content."
            elif field.startswith("captions.") and field != "captions.present" and not evidence["final"]["captions"]["present"]:
                reason, text = "inactive_setting", "Caption settings are inactive because the final preview hides captions."
            if reason:
                exclusions.append({"reason": reason, "summary": text, "evidence": refs})
            else:
                candidates.append({"setting": field, "before": before, "value": after,
                                   "summary": _summary(field, before, after), "evidence": refs})
        if evidence["instructions_excluded"]:
            exclusions.append({"reason": "video_instructions", "summary": "Video instructions stay with this project.",
                               "evidence": [evidence["initial_revision"]]})
        return {"version": VERSION, "binding": copy.deepcopy(request["binding"]),
                "summary": "Reusable changes are ready to review. Nothing was saved." if candidates else
                           "No reusable preference was found. Nothing was saved.",
                "changes": changes, "candidates": candidates, "exclusions": exclusions}


def validate_result(request, result):
    """Only evidence-derived closed guidance is accepted from an injected analyzer."""
    validate_request(request)
    try:
        # Canonical comparison preserves nested type distinctions (True cannot stand for 1).
        if (type(result) is not dict or canonical(result) != canonical(LocalAnalyzer().analyze(request))):
            raise LearningError("invalid_result")
    except (TypeError, ValueError, KeyError, AttributeError, OverflowError, RecursionError):
        raise LearningError("invalid_result") from None
    return result


def validate_stored_result(request, result):
    """Validate a persisted proposal without rerunning a possibly-updated analyzer."""
    validate_request(request)
    try:
        _require(type(result) is dict and set(result) == {
            "version", "binding", "summary", "changes", "candidates", "exclusions"})
        _require(type(result["version"]) is int and result["version"] == VERSION
                 and canonical(result["binding"]) == canonical(request["binding"])
                 and _text(result["summary"], 400))
        evidence = request["evidence"]
        change_rows = [{"revision": item["revision"], "target": item["operation"]["target"],
                        "action": item["operation"]["action"]} for item in evidence["changes"]]
        _require(type(result["changes"]) is list and canonical(result["changes"]) == canonical(change_rows))
        _require(type(result["candidates"]) is list and type(result["exclusions"]) is list)
        all_ids = {evidence["initial_revision"], *(x["revision"] for x in evidence["changes"])}
        seen_settings = set()
        for candidate in result["candidates"]:
            _require(type(candidate) is dict and set(candidate) == {"setting", "before", "value", "summary", "evidence"})
            field = candidate["setting"]
            _require(type(field) is str and field in set(FIELDS.values()) and field not in seen_settings
                     and _text(candidate["summary"], 400))
            before, after = _value(evidence["baseline"], field), _value(evidence["final"], field)
            contributing = [x for x in evidence["changes"] if FIELDS.get(x["operation"]["action"]) == field]
            _require(contributing and before != after and candidate["before"] == before
                     and candidate["value"] == after
                     and candidate["evidence"] == [x["revision"] for x in contributing])
            _require(canonical(candidate["before"]) == canonical(before)
                     and canonical(candidate["value"]) == canonical(after))
            _require(not any(VIDEO_ONLY.search(x["request"]) or CONTENT_SPECIFIC.search(x["request"])
                             for x in contributing))
            _require(field != "visuals.cards" and not (
                field.startswith("captions.") and field != "captions.present"
                and not evidence["final"]["captions"]["present"]))
            seen_settings.add(field)
        allowed_reasons = {"current_video_only", "content_specific", "net_reversal", "content_count",
                           "inactive_setting", "video_instructions"}
        for exclusion in result["exclusions"]:
            _require(type(exclusion) is dict and set(exclusion) == {"reason", "summary", "evidence"}
                     and exclusion["reason"] in allowed_reasons and _text(exclusion["summary"], 400)
                     and type(exclusion["evidence"]) is list and exclusion["evidence"]
                     and all(_id(item) and item in all_ids for item in exclusion["evidence"]))
        _require(bool(result["candidates"]) == result["summary"].startswith("Reusable changes"))
    except (LearningError, EditError, TypeError, ValueError, KeyError, AttributeError,
            OverflowError, RecursionError):
        raise LearningError("invalid_result") from None
    return result


class Learning:
    def __init__(self, projects, *, store):
        self.projects, self.store = projects, store

    def _scope(self, principal, project_id):
        project = self.projects.open(principal, project_id)
        return project.account, project.program, project.id

    def request(self, principal, project_id, revision):
        if not _id(revision):
            raise LearningError("stale_source")
        return self.store.enqueue(self._scope(principal, project_id), revision)

    def status(self, principal, project_id):
        return self.store.status(self._scope(principal, project_id))

    def retry(self, principal, project_id, revision, analysis_id):
        if not _id(revision):
            raise LearningError("stale_source")
        if not _id(analysis_id):
            raise LearningError("not_found")
        return self.store.enqueue(self._scope(principal, project_id), revision, retry_id=analysis_id)

    def preferences(self, principal, project_id):
        return self.store.preferences(self._scope(principal, project_id))

    def save_preferences(self, principal, project_id, proposal_id, base_version, preference_scope, settings):
        from .taste import SCOPES, SETTINGS
        if (not _id(proposal_id) or not _text(base_version, 200) or preference_scope not in SCOPES
                or type(settings) is not list or not 0 < len(settings) <= len(SETTINGS)
                or any(type(field) is not str or field not in SETTINGS for field in settings)
                or len(set(settings)) != len(settings)):
            raise LearningError("proposal_invalid")
        return self.store.save_preferences(self._scope(principal, project_id), proposal_id,
                                           base_version, preference_scope, settings)

    def forget_preference(self, principal, project_id, preference_id):
        if not _id(preference_id):
            raise LearningError("not_found")
        return self.store.forget_preference(self._scope(principal, project_id), preference_id)

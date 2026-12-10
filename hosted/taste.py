"""Hosted preferences derived only from approved learning candidates."""
from __future__ import annotations

import copy
import json

SCOPES = ("account", "style", "project")
SETTINGS = ("captions.present", "captions.size_pct", "captions.words_per_caption",
            "visuals.zooms", "music", "sound")


def applicable(connection, scope, style_id):
    account, program, project_id = scope
    return connection.execute(
        "SELECT id, scope, setting, value FROM taste_preferences WHERE account = ? AND program = ? "
        "AND (scope = 'account' OR (scope = 'style' AND context = ?) "
        "OR (scope = 'project' AND context = ?)) "
        "ORDER BY CASE scope WHEN 'account' THEN 0 WHEN 'style' THEN 1 ELSE 2 END, setting",
        (account, program, style_id, project_id)).fetchall()


def apply(guidance, rules):
    """Return effective guidance and the rules that influenced the snapshot."""
    out = copy.deepcopy(guidance)
    effective = {rule["setting"]: rule for rule in rules}
    applied = []
    for setting in SETTINGS:
        rule = effective.get(setting)
        if not rule:
            continue
        value = json.loads(rule["value"])
        block, _, field = setting.partition(".")
        if block == "captions":
            cap = out.get("captions", {})
            if field == "present":
                out["captions"] = {"present": False}
            elif cap.get("present", True):
                # Materialise the normal hosted caption defaults for sparse base styles.
                out["captions"] = {**{
                    "present": True, "y_pct": 70, "size_pct": 5, "words_per_caption": 3,
                    "lines": 2, "case": "sentence",
                }, **cap, field: value}
            else:
                continue
        else:
            out.setdefault("taste", {})[setting] = value
        applied.append(dict(rule))
    return out, applied

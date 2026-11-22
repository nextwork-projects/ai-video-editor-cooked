#!/usr/bin/env python3
"""Private child: direct unchanged engine call; never the provider/cache CLI."""
import importlib.util
import os
import sys
from types import SimpleNamespace

from common import (CONFIG, ENGINE, MODEL_COMMIT, MODEL_HASHES, OUTPUT, RAW, Failure,
                    private_json, strict_json, validate_config, validate_tokens,
                    verify_input, verify_models)
from worker import provenance


def transcribe_native(module, media):
    # Exact original inference and recheck implementation, no CLI/key/cache access.
    return module.transcribe(SimpleNamespace(media=str(media), lang=None), "whisper", [])


def main():
    os.umask(0o077)
    provenance()  # Source and all four model files checked again before the import.
    config = validate_config(strict_json(CONFIG, "E_CONFIG"))
    verify_input(RAW, config)
    script = ENGINE / "plugins/ai-editor/skills/cut/scripts/transcribe.py"
    sys.path.insert(0, str(script.parent))  # Original recheck imports build_timeline/textnorm.
    spec = importlib.util.spec_from_file_location("native_transcribe", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if module.models.WHISPER["small"] != (MODEL_COMMIT, MODEL_HASHES):
        raise Failure("E_MODEL")
    tokens = transcribe_native(module, RAW)
    validate_tokens(tokens, strict_json(OUTPUT / "timing.json", "E_TOKENS")["duration"])
    verify_models()
    verify_input(RAW, config)
    private_json(OUTPUT / "words.raw.json", tokens)


if __name__ == "__main__":
    main()

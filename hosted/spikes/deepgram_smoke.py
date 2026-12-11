"""Live smoke test for the Deepgram transcriber before it becomes the default.

Reads the operator key from DEEPGRAM_API_KEY / KEMBAR_STYLE_DEEPGRAM_API_KEY in the
environment, or a DEEPGRAM_API_KEY= line in ~/.ai-video-editor/.env (never printed).
Synthesizes short English (and Indonesian, when the macOS voice exists) speech with
`say`, transcribes it through hosted.style_analysis.deepgram_transcriber, and checks
word count, monotonic timestamps and spacing entries.

Usage: python3 hosted/spikes/deepgram_smoke.py
Exit: 0 = words came back sane, 2 = no key, 3 = API/transport failure.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from hosted.style_analysis import deepgram_key, deepgram_transcriber


def find_key():
    return deepgram_key()


def synth(phrase, out, voice=None):
    cmd = ["say"]
    if voice:
        cmd += ["-v", voice]
    cmd += ["-o", str(out), phrase]
    subprocess.run(cmd, check=True, capture_output=True, timeout=60)


def main():
    key = find_key()
    if not key:
        print("No Deepgram key found. Set DEEPGRAM_API_KEY in the environment, or add a")
        print("DEEPGRAM_API_KEY=... line to ~/.ai-video-editor/.env (your own terminal):")
        print("  printf '\\nDEEPGRAM_API_KEY=%s\\n' 'your-key' >> ~/.ai-video-editor/.env")
        return 2
    if not shutil.which("say") or not shutil.which("ffmpeg"):
        print("Needs macOS `say` and ffmpeg to synthesize the test speech.")
        return 3
    transcribe = deepgram_transcriber(key)
    cases = [("en", None, "This caption style measures every cut and every word on screen.")]
    try:
        cases.append(("id", "Damayanti", "Gaya caption ini mengukur setiap potongan dan setiap kata di layar."))
    except Exception:
        pass
    status = 0
    with tempfile.TemporaryDirectory(prefix="deepgram-smoke-") as tmp:
        for label, voice, phrase in cases:
            aiff = Path(tmp) / f"{label}.aiff"
            try:
                synth(phrase, aiff, voice)
            except Exception as error:
                print(f"{label}: synthesis skipped ({type(error).__name__})")
                continue
            try:
                words = transcribe(aiff)
            except urllib.error.HTTPError as error:
                print(f"{label}: Deepgram HTTP {error.code} (key rejected or quota?)")
                return 3
            except Exception as error:
                print(f"{label}: transcription failed: {type(error).__name__}: {error}")
                return 3
            spoken = [w for w in words if w["type"] == "word"]
            monotonic = all(words[i]["start"] <= words[i + 1]["start"] for i in range(len(words) - 1))
            print(f"{label}: {len(spoken)} words, {len(words) - len(spoken)} spacing, "
                  f"monotonic={monotonic}")
            for w in spoken[:6]:
                print(f"  {w['start']:.2f}-{w['end']:.2f} {w['text']}")
            if not spoken or not monotonic:
                status = 3
    print("SMOKE OK" if status == 0 else "SMOKE FAILED")
    return status


if __name__ == "__main__":
    sys.exit(main())

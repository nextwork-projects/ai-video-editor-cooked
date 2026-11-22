"""Fixed shared configuration for the local upload spike. Fixture values only."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from hosted.uploads import MediaConfig  # noqa: E402

# Fixture media acceptance only, not a selected production policy: it matches the
# files make_boundary_media.py builds (MOV family, H.264 video, AAC audio).
SPIKE_MEDIA = MediaConfig(
    containers=("mov",), video_codecs=("h264",), audio_codecs=("aac",),
    require_audio=True, probe_timeout=60, decode_timeout=120,
)

# Local fixture capacity for repeated runs; not an early-access or product number.
FIXTURE_PROJECT_CAPACITY = 100

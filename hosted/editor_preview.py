"""Render-plan inputs for the authenticated, live project canvas."""
import json
from functools import lru_cache
from hashlib import sha256
from http.client import HTTPSConnection, HTTPException
from pathlib import Path, PurePosixPath
from zipfile import ZipFile, BadZipFile

from .edits import EditError, DIGEST
from .uploads import MAX_BYTES

MEDIA_TYPES = {
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
    ".webp": "image/webp", ".gif": "image/gif",
    ".mp4": "video/mp4", ".webm": "video/webm",
    ".wav": "audio/wav", ".mp3": "audio/mpeg", ".m4a": "audio/mp4",
}


def composition(edits, scope, revision, name=None):
    manifest = edits.store.revision(scope, revision)
    if manifest is None:
        raise EditError("not_found")
    with edits.store.db.transaction() as db:
        row = db.execute(
            "SELECT stills_artifact FROM edit_jobs WHERE account=? AND program=? AND project_id=? "
            "AND id=? AND state='completed'", (*scope, manifest["binding"]["id"])).fetchone()
    if not row or not row[0]:
        if name is None:
            return {"plan": None}
        raise EditError("not_found")
    try:
        archive = json.loads(row[0])["archive"]
        if not DIGEST.fullmatch(archive["key"]):
            raise EditError("not_found")
        path = edits.videos.finalized_path(archive["key"])
        if path.stat().st_size != archive["bytes"]:
            raise EditError("not_found")
        if name == "cut.mp4":
            cut = edits._cut_media(scope, manifest["cut_revision"]).open("rb")
            if cut.seek(0, 2) != manifest["cut_bytes"]:
                cut.close()
                raise EditError("not_found")
            cut.seek(0)
            return cut, manifest["cut_bytes"], MEDIA_TYPES[".mp4"]
        with ZipFile(path) as source:
            if name is None:
                with source.open("plan.json") as file:
                    maximum = 20 * 1024 * 1024
                    raw = file.read(maximum + 1)
                if len(raw) > maximum or sha256(raw).hexdigest() != manifest["plan_sha256"]:
                    raise EditError("not_found")
                return {"plan": json.loads(raw)}
            member = PurePosixPath(name)
            kind = MEDIA_TYPES.get(member.suffix.lower())
            if (len(member.parts) < 2 or member.parts[0] not in ("images", ".sfx", "media") or
                    ".." in member.parts or name != member.as_posix() or not kind):
                raise EditError("not_found")
            info = source.getinfo(name)
            if not 0 < info.file_size <= MAX_BYTES:
                raise EditError("not_found")
            return source.open(info), info.file_size, kind
    except (BadZipFile, KeyError, ValueError, TypeError, OSError):
        raise EditError("not_found") from None


def player_bundle(name):
    """The installed Cooked renderer's preview bundle, built during setup."""
    dist = Path.home() / ".ai-video-editor" / "remotion" / "preview" / "dist"
    source = (dist / name).read_bytes()
    return source.replace(b"https://fonts.gstatic.com/", b"/assets/editor-fonts/")


@lru_cache(maxsize=128)
def player_font(name):
    """Load a versioned font over the server's connection, never the project browser's."""
    connection = HTTPSConnection("fonts.gstatic.com", timeout=8)
    try:
        connection.request("GET", "/" + name)
        response = connection.getresponse()
        if response.status != 200:
            raise FileNotFoundError(name)
        limit = 512 * 1024
        data = response.read(limit + 1)
        if not 0 < len(data) <= limit or data[:4] not in (b"wOF2", b"wOFF", b"\x00\x01\x00\x00", b"OTTO"):
            raise FileNotFoundError(name)
        return data
    except (OSError, HTTPException) as error:
        raise FileNotFoundError(name) from error
    finally:
        connection.close()

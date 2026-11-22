"""Local mailbox outbox: the development stand-in for sending a sign-in link.

    python3 -m hosted.mailbox --state-dir DIR --latest
    python3 -m hosted.mailbox --state-dir DIR --count

The outbox is an owner-only JSON Lines file (`0600`) in the configured state directory. It exists so
the sign-in journey can be exercised without choosing or paying for a mail provider. Production does
not use it: `hosted.config` refuses production because real delivery is part of LAUNCH-03/D-04.

The raw link is written here on purpose, exactly where an inbox would hold it, and nowhere else: the
API returns no token, the request log never includes one, and this file stays outside Git.
"""
from __future__ import annotations

import json
import os
import stat
import sys
from datetime import datetime, timezone
from pathlib import Path


class OutboxError(Exception):
    """Delivery could not be recorded; the caller must not claim a link was sent."""


class LocalOutbox:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(mode=0o700, parents=False, exist_ok=True)

    def deliver(self, address, token, expires_at, origin):
        record = {
            "at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "to": address,
            "link": f"{origin.rstrip('/')}/access#token={token}",
            "expires_at": expires_at.isoformat().replace("+00:00", "Z"),
        }
        line = json.dumps(record, ensure_ascii=True).encode("utf-8") + b"\n"
        try:
            descriptor = os.open(self.path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
            try:
                os.fchmod(descriptor, 0o600)
                os.write(descriptor, line)
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
        except OSError as error:
            raise OutboxError("the local mailbox could not record the link") from error
        return record

    def _records(self):
        if not self.path.exists():
            return []
        info = self.path.stat()
        if stat.S_IMODE(info.st_mode) & 0o077:
            raise OutboxError("the local mailbox must not be readable by other users")
        records = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                records.append(json.loads(line))
        return records

    def latest(self):
        records = self._records()
        return records[-1] if records else None

    def count(self):
        return len(self._records())


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    state_dir, action = None, None
    index = 0
    while index < len(argv):
        item = argv[index]
        if item == "--state-dir" and index + 1 < len(argv):
            state_dir = argv[index + 1]
            index += 2
            continue
        if item in ("--latest", "--count"):
            action = item
            index += 1
            continue
        print("usage: python3 -m hosted.mailbox --state-dir DIR (--latest | --count)", file=sys.stderr)
        return 2
    if state_dir is None or action is None:
        print("usage: python3 -m hosted.mailbox --state-dir DIR (--latest | --count)", file=sys.stderr)
        return 2
    outbox = LocalOutbox(Path(state_dir) / "mail-outbox.jsonl")
    try:
        if action == "--count":
            print(json.dumps({"messages": outbox.count()}))
            return 0
        record = outbox.latest()
    except (OutboxError, ValueError) as error:
        print(json.dumps({"error": str(error)}))
        return 1
    if record is None:
        print(json.dumps({"messages": 0}))
        return 1
    print(json.dumps(record, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

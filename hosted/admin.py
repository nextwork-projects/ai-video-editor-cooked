"""Operator commands for the local hosted foundation. Not request endpoints.

    python3 -m hosted.admin status
    python3 -m hosted.admin grant --address creator@example.invalid [--event-id local-1]

`grant` records one controlled test grant for an account that has already verified its mailbox, using
the same `Admission.accept` boundary a payment event will use later. It cannot run in production
(`hosted.config` refuses to start production, and the core refuses a test grant there by name). No
price, plan, expiry or payment is implied: this is the development stand-in for LAUNCH-03's verified
activation.

`status` prints counts only: no addresses, account ids, tokens or paths.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone

from .admission import TEST_GRANT, GrantEvent
from .api.app import Composition
from .config import Config, ConfigError


def _composition():
    return Composition.build(Config.from_env())


def _status(args):
    composition = _composition()
    try:
        database = composition.database
        with database.transaction() as connection:
            counts = {
                "accounts": connection.execute("SELECT count(*) FROM accounts").fetchone()[0],
                "projects": connection.execute("SELECT count(*) FROM projects").fetchone()[0],
                "deleted_projects": connection.execute(
                    "SELECT count(*) FROM project_tombstones").fetchone()[0],
                "master_consumptions": connection.execute(
                    "SELECT count(*) FROM master_consumptions").fetchone()[0],
                "grants": connection.execute("SELECT count(*) FROM grants").fetchone()[0],
                "sessions": connection.execute("SELECT count(*) FROM sessions").fetchone()[0],
                "events": connection.execute("SELECT count(*) FROM events").fetchone()[0],
            }
        print(json.dumps({"environment": composition.config.environment, "counts": counts,
                          "schema": list(database.migrations())}, sort_keys=True))
    finally:
        composition.close()
    return 0


def _grant(args):
    composition = _composition()
    try:
        if composition.config.environment == "production":
            print(json.dumps({"ok": False, "error": "production grants are not implemented"}))
            return 1
        address = args.address.strip().casefold()
        account = composition.access.accounts.by_address(address)
        if account is None:
            print(json.dumps({"ok": False, "error": "no verified account for that address"}))
            return 1
        event_id = args.event_id or f"local-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')}"
        event = GrantEvent(event_id=event_id, source=TEST_GRANT,
                           environment=composition.config.environment,
                           account=account.id, occurred_at=datetime.now(timezone.utc))
        result = composition.admission.accept(event)
        print(json.dumps({"ok": result.outcome in ("granted", "duplicate"), **result.to_dict()},
                         sort_keys=True))
        return 0 if result.outcome in ("granted", "duplicate") else 1
    finally:
        composition.close()


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python3 -m hosted.admin")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status")
    grant = commands.add_parser("grant")
    grant.add_argument("--address", required=True)
    grant.add_argument("--event-id")
    args = parser.parse_args(argv)
    try:
        return _status(args) if args.command == "status" else _grant(args)
    except ConfigError as error:
        print(json.dumps({"ok": False, "error": error.message, "names": list(error.names)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

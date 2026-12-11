"""Read-only waitlist adapters.

`FileWaitlist` is a staging/development stand-in for the landing page's list. It reads a JSON array of
addresses once at composition and can reload it explicitly; it never writes. Production does not use
it: the real landing-page binding is LAUNCH-03, and `hosted.config` refuses to start production
without that decision.
"""
from __future__ import annotations

from .access import Waitlist
from .config import load_waitlist


class FileWaitlist(Waitlist):
    def __init__(self, path):
        self.path = path
        self._addresses = frozenset()
        self.reload()

    def reload(self):
        self._addresses = frozenset(load_waitlist(self.path))
        return len(self._addresses)

    def contains(self, address):
        return address in self._addresses

    @property
    def size(self):
        return len(self._addresses)


class EmptyWaitlist(Waitlist):
    """An explicit empty list for tests and readiness checks. It authenticates nobody."""

    def contains(self, address):
        return False

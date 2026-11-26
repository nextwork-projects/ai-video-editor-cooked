"""Bounded local proposal worker. No style-writing or external-provider capability.

    python3 -m hosted.learning_worker once
    python3 -m hosted.learning_worker serve
"""
from __future__ import annotations

import argparse
import time

from .learning import LearningError, LocalAnalyzer


class Worker:
    def __init__(self, learning, analyzer=None):
        self.store = learning.store
        self.analyzer = analyzer if analyzer is not None else LocalAnalyzer()

    def run_once(self):
        job = self.store.claim()
        if job is None:
            return False
        try:
            request = self.store.work_input(job)
            if request is None:
                return True  # stale/invalid input already released this attempt's lease
            result = self.analyzer.analyze(request)
            if not self.store.publish(job, result):
                self.store.fail(job, "invalid_result")  # attempt-safe; cannot clear a newer claim
        except LearningError as error:
            self.store.fail(job, error.code)
        except Exception:
            # Neither request contents nor exception text is logged or persisted.
            self.store.fail(job, "analysis_failed", retry=True)
        return True


def main(argv=None):
    from .api.app import Composition
    from .config import Config
    parser = argparse.ArgumentParser(prog="python3 -m hosted.learning_worker")
    parser.add_argument("command", choices=("once", "serve"), nargs="?", default="once")
    args = parser.parse_args(argv)
    parts = Composition.build(Config.from_env())
    worker = Worker(parts.learning)
    try:
        if args.command == "once":
            worker.run_once()
        else:
            while True:
                if not worker.run_once():
                    time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        parts.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

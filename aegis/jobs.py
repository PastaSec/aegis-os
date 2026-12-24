"""Background jobs for slow work (scans, radio connects) so the screen stays live.

A screen starts a ``Job`` and polls ``running`` on each redraw. ``cancel``
sets a flag the work can check and kills a registered subprocess.
"""
from __future__ import annotations

import subprocess
import threading
import time
from typing import Any, Callable

from aegis.log import log_exception


class Job:
    """Runs work in a background thread. The screen polls ``running``."""

    def __init__(self, label: str, work: Callable[["Job"], Any]) -> None:
        self.label = label
        self.work = work
        self.started = time.monotonic()
        self.finished: float | None = None
        self.result: Any = None
        self.error: str = ""
        self.cancel_requested = threading.Event()
        self.process: subprocess.Popen | None = None
        self._thread = threading.Thread(target=self._run, name=f"aegis-job-{label}", daemon=True)

    def start(self) -> "Job":
        self._thread.start()
        return self

    def _run(self) -> None:
        try:
            self.result = self.work(self)
        except Exception as exc:  # never let a job crash the Runtime
            log_exception(f"Job failed: {self.label}", exc)
            self.error = f"{self.label} failed ({type(exc).__name__}). Details are in logs/aegis.log."
        finally:
            self.finished = time.monotonic()

    @property
    def running(self) -> bool:
        return self.finished is None

    @property
    def elapsed(self) -> int:
        return int((self.finished or time.monotonic()) - self.started)

    def cancel(self) -> None:
        self.cancel_requested.set()
        proc = self.process
        if proc and proc.poll() is None:
            try:
                proc.kill()
            except OSError:
                pass

    def wait(self, timeout: float | None = None) -> None:
        self._thread.join(timeout)

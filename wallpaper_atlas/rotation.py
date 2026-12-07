from collections import deque
from contextlib import closing
import logging
from threading import Event, Lock, Timer
from time import monotonic

from .atlas import AllExcluded
from .library import Library


logger = logging.getLogger(__name__)


class Rotation:
    """Run deadlines on the card executor even inside a native Windows menu."""

    def __init__(self, executor, directory, selection, exclude, interval, load, apply, *, deadline=None):
        self.executor = executor
        self.directory = directory
        self.selection = selection
        self.exclude = exclude
        self.interval = interval
        self.load = load
        self.apply = apply
        self.stop = Event()
        self.lock = Lock()
        self.completed = deque(maxlen=100)
        self.preload = None
        self.preview = None
        self._schedule(deadline)

    def _schedule(self, deadline=None):
        self.deadline = deadline if deadline is not None else monotonic() + self.interval
        self.timer = Timer(self.interval if deadline is None else max(0, deadline - monotonic()), self._submit)
        self.timer.daemon = True
        self.timer.start()

    def _submit(self):
        with self.lock:
            if not self.stop.is_set():
                self.executor.submit(self._rotate)

    def offer(self, preload, preview=None):
        with self.lock:
            self.preload = preload
            self.preview = preview

    def _rotate(self):
        with self.lock:
            if self.stop.is_set():
                return
            preload, self.preload = self.preload, None
            preview = self.preview
        if preload is not None and (not preload.done() or preload.cancelled() or preload.exception()):
            preload = None
        started = monotonic()
        try:
            card = self.load(self.directory, self.selection, None, self.exclude, preload, stop=self.stop, preview=preview)
            status = "applied"
        except AllExcluded:
            card, status = None, "all_excluded"
        except Exception as error:
            card, status = None, "load_error"
            if not self.stop.is_set():
                logger.warning("Rotation load failed (%s)", type(error).__name__)
        with self.lock:
            if self.stop.is_set():
                return
            if card:
                record, path = card
                try:
                    self.apply(path)
                    with closing(Library(self.directory)) as db:
                        db.select(record["id"])
                        db.mark_applied(record["id"])
                    self.exclude = record["id"]
                except Exception as error:
                    logger.warning("Rotation application failed (%s)", type(error).__name__)
                    card, status = None, "auto_error"
            self.completed.append((card, status))
            logger.debug("Rotation %s, late %.3fs, duration %.3fs",
                         status, started - self.deadline, monotonic() - started)
            if status != "auto_error" and not self.stop.is_set():
                self._schedule()

    def poll_delay(self):
        with self.lock:
            if self.completed:
                return 20
            return max(20, int((self.deadline - monotonic()) * 1000))

    def drain(self, cancel=False):
        if cancel:
            self.stop.set()
        with self.lock:
            if cancel:
                self.timer.cancel()
            results = list(self.completed)
            self.completed.clear()
            return results

import atexit
import logging
import subprocess
import threading

logger = logging.getLogger(__name__)


class CaffeinateThread(threading.Thread):
    """Background thread that manages a caffeinate subprocess to prevent macOS sleep.

    Flags default to -si:
      -s  prevent system sleep — keeps the Mac awake even with the lid closed (AC power only)
      -i  prevent idle sleep
    """

    def __init__(self, flags: str = "-si") -> None:
        super().__init__(daemon=True, name="caffeinate-thread")
        self._flags = flags.split()
        self._process: subprocess.Popen | None = None
        self._active = threading.Event()
        self._stop = threading.Event()
        self._lock = threading.Lock()
        atexit.register(self._kill_caffeinate)

    # ------------------------------------------------------------------ thread

    def run(self) -> None:
        while not self._stop.is_set():
            self._active.wait(timeout=1.0)
            if self._stop.is_set():
                break
            if self._active.is_set():
                self._start_caffeinate()
                while self._active.is_set() and not self._stop.is_set():
                    with self._lock:
                        died = self._process is not None and self._process.poll() is not None
                    if died:
                        self._start_caffeinate()
                    self._stop.wait(timeout=1.0)
                self._kill_caffeinate()

    # -------------------------------------------------------- caffeinate control

    def _start_caffeinate(self) -> None:
        with self._lock:
            if self._process is None or self._process.poll() is not None:
                self._process = subprocess.Popen(
                    ["caffeinate"] + self._flags,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                logger.debug("caffeinate started pid=%d", self._process.pid)

    def _kill_caffeinate(self) -> None:
        with self._lock:
            proc = self._process
            self._process = None
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
            logger.debug("caffeinate stopped")

    # ------------------------------------------------------------------ public

    def activate(self) -> None:
        """Prevent the system from sleeping."""
        self._active.set()
        logger.debug("activated")

    def deactivate(self) -> None:
        """Allow the system to sleep normally."""
        self._active.clear()
        logger.debug("deactivated")

    @property
    def is_active(self) -> bool:
        return self._active.is_set()

    def shutdown(self) -> None:
        """Stop the thread and release caffeinate."""
        self._stop.set()
        self._active.set()  # unblock the wait
        self.join(timeout=5)

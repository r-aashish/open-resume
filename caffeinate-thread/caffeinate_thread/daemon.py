"""Unix-socket daemon and client for caffeinate-thread.

Protocol: plain text commands over a Unix domain socket.
  activate    -> "ok"
  deactivate  -> "ok"
  status      -> "active" | "inactive"
  stop        -> "stopping"
"""

import logging
import os
import signal
import socket
import sys
import threading
from pathlib import Path

from .core import CaffeinateThread

logger = logging.getLogger(__name__)

SOCKET_PATH = Path.home() / ".caffeinate-thread.sock"
PID_FILE = Path.home() / ".caffeinate-thread.pid"


class CaffeinateDaemon:
    def __init__(self, socket_path: Path = SOCKET_PATH, flags: str = "-si") -> None:
        self.socket_path = socket_path
        self._thread = CaffeinateThread(flags=flags)
        self._server: socket.socket | None = None
        self._running = False

    def start(self) -> None:
        self.socket_path.unlink(missing_ok=True)

        self._server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self._server.bind(str(self.socket_path))
        self._server.listen(5)
        self._server.settimeout(1.0)

        self._thread.start()
        self._running = True
        PID_FILE.write_text(str(os.getpid()))

        for sig in (signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, self._on_signal)

        logger.info("daemon listening on %s (pid %d)", self.socket_path, os.getpid())

        try:
            while self._running:
                try:
                    conn, _ = self._server.accept()
                except socket.timeout:
                    continue
                threading.Thread(
                    target=self._handle, args=(conn,), daemon=True
                ).start()
        finally:
            self._shutdown()

    def _handle(self, conn: socket.socket) -> None:
        try:
            cmd = conn.recv(256).decode().strip()
            if cmd == "activate":
                self._thread.activate()
                conn.sendall(b"ok")
            elif cmd == "deactivate":
                self._thread.deactivate()
                conn.sendall(b"ok")
            elif cmd == "status":
                conn.sendall(b"active" if self._thread.is_active else b"inactive")
            elif cmd == "stop":
                conn.sendall(b"stopping")
                conn.close()
                self._running = False
                return
            else:
                conn.sendall(b"unknown command")
        except Exception as exc:  # noqa: BLE001
            logger.debug("connection error: %s", exc)
        finally:
            conn.close()

    def _shutdown(self) -> None:
        self._thread.shutdown()
        if self._server:
            self._server.close()
        self.socket_path.unlink(missing_ok=True)
        PID_FILE.unlink(missing_ok=True)
        logger.info("daemon stopped")

    def _on_signal(self, _signum, _frame) -> None:
        self._running = False


class CaffeinateClient:
    def __init__(self, socket_path: Path = SOCKET_PATH) -> None:
        self.socket_path = socket_path

    def _send(self, cmd: str) -> str:
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(2.0)
        try:
            sock.connect(str(self.socket_path))
            sock.sendall(cmd.encode())
            return sock.recv(256).decode().strip()
        finally:
            sock.close()

    def activate(self) -> str:
        return self._send("activate")

    def deactivate(self) -> str:
        return self._send("deactivate")

    def status(self) -> str:
        return self._send("status")

    def stop(self) -> str:
        return self._send("stop")

    def is_running(self) -> bool:
        try:
            self.status()
            return True
        except (ConnectionRefusedError, FileNotFoundError, socket.timeout, OSError):
            return False


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("--flags", default="-si")
    p.add_argument("--verbose", "-v", action="store_true")
    args = p.parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    CaffeinateDaemon(flags=args.flags).start()

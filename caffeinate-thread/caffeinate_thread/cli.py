import argparse
import logging
import subprocess
import sys

from .core import CaffeinateThread
from .daemon import CaffeinateClient, CaffeinateDaemon


def _client() -> CaffeinateClient:
    return CaffeinateClient()


def _ensure_daemon() -> None:
    client = _client()
    if not client.is_running():
        subprocess.Popen(
            [sys.executable, "-m", "caffeinate_thread.daemon"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        import time
        time.sleep(0.4)


def cmd_daemon(args) -> None:
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    CaffeinateDaemon(flags=args.flags).start()


def cmd_activate(_args) -> None:
    try:
        _ensure_daemon()
        print(_client().activate())
    except (ConnectionRefusedError, FileNotFoundError, OSError):
        sys.exit("Error: could not reach daemon. Try: caffeinate-thread daemon &")


def cmd_deactivate(_args) -> None:
    try:
        print(_client().deactivate())
    except (ConnectionRefusedError, FileNotFoundError, OSError):
        sys.exit("Error: daemon not running.")


def cmd_status(_args) -> None:
    try:
        print(_client().status())
    except (ConnectionRefusedError, FileNotFoundError, OSError):
        print("daemon not running")


def cmd_stop(_args) -> None:
    try:
        print(_client().stop())
    except (ConnectionRefusedError, FileNotFoundError, OSError):
        print("daemon not running")


def cmd_run(args) -> int:
    command = args.command
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        sys.exit("Usage: caffeinate-thread run [--flags FLAGS] -- <command> [args...]")

    thread = CaffeinateThread(flags=args.flags)
    thread.start()
    thread.activate()
    try:
        return subprocess.run(command).returncode
    finally:
        thread.deactivate()
        thread.shutdown()


def main() -> None:
    p = argparse.ArgumentParser(
        prog="caffeinate-thread",
        description="Prevent macOS from sleeping while an AI agent is working.",
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("daemon", help="Start the background daemon (foreground)")
    d.add_argument("--flags", default="-si", help="caffeinate flags (default: -si)")
    d.add_argument("--verbose", "-v", action="store_true")
    d.set_defaults(func=cmd_daemon)

    sub.add_parser("activate", help="Activate caffeinate (auto-starts daemon if needed)").set_defaults(
        func=cmd_activate
    )
    sub.add_parser("deactivate", help="Deactivate caffeinate, allow normal sleep").set_defaults(
        func=cmd_deactivate
    )
    sub.add_parser("status", help="Show current state").set_defaults(func=cmd_status)
    sub.add_parser("stop", help="Shut down the daemon").set_defaults(func=cmd_stop)

    r = sub.add_parser("run", help="Run a command with caffeinate active, release when done")
    r.add_argument("--flags", default="-si")
    r.add_argument("command", nargs=argparse.REMAINDER)
    r.set_defaults(func=cmd_run)

    args = p.parse_args()
    result = args.func(args)
    if isinstance(result, int):
        sys.exit(result)

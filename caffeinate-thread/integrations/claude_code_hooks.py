#!/usr/bin/env python3
"""
Claude Code hook script — activate/deactivate caffeinate-thread.

Add to .claude/settings.json:

  "hooks": {
    "UserPromptSubmit": [
      {
        "hooks": [
          { "type": "command", "command": "python3 ~/caffeinate-thread/integrations/claude_code_hooks.py activate" }
        ]
      }
    ],
    "Stop": [
      {
        "hooks": [
          { "type": "command", "command": "python3 ~/caffeinate-thread/integrations/claude_code_hooks.py deactivate" }
        ]
      }
    ]
  }
"""

import subprocess
import sys
import time


def _daemon_running() -> bool:
    result = subprocess.run(
        ["caffeinate-thread", "status"],
        capture_output=True,
        timeout=2,
    )
    return result.returncode == 0 and b"not running" not in result.stdout


def _ensure_daemon() -> None:
    if not _daemon_running():
        subprocess.Popen(
            ["caffeinate-thread", "daemon"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        time.sleep(0.4)


def main() -> None:
    if len(sys.argv) < 2 or sys.argv[1] not in ("activate", "deactivate"):
        sys.exit("Usage: claude_code_hooks.py activate|deactivate")

    cmd = sys.argv[1]

    if cmd == "activate":
        _ensure_daemon()

    subprocess.run(["caffeinate-thread", cmd], check=False)


if __name__ == "__main__":
    main()

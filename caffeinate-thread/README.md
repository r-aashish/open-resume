# caffeinate-thread

A lightweight background daemon that activates macOS [`caffeinate`](https://ss64.com/mac/caffeinate.html) the moment an AI agent starts working and releases it the moment the agent responds — so your Mac never sleeps mid-session, but still sleeps normally when you're idle.

## How it works

```
you send prompt → activate caffeinate → agent thinks → agent responds → deactivate caffeinate
```

A Unix-socket daemon runs in the background. Your shell (or Claude Code hook) sends `activate` when you kick off a request and `deactivate` when it returns. The daemon manages a `caffeinate` subprocess whose lifetime exactly matches agent activity.

### Lid-close support

The default flags are `-si`:

| Flag | Effect |
|------|--------|
| `-s` | Prevent **system sleep** — keeps running even with the lid closed *(AC power only)* |
| `-i` | Prevent **idle sleep** |

When `deactivate` is sent (agent done), caffeinate exits immediately and normal power management resumes — closing the lid will sleep the machine as usual.

> **Note:** `-s` only works on AC power. On battery, macOS will still sleep with the lid closed regardless.

---

## Installation

```bash
pip install .
```

This installs the `caffeinate-thread` CLI.

---

## Usage

### Start the daemon (one-time, survives shell sessions)

```bash
caffeinate-thread daemon &
```

Or start it automatically via [shell integration](#shell-integration-zsh--bash) or [launchd](#run-at-login-launchd).

### Manual control

```bash
caffeinate-thread activate    # start preventing sleep
caffeinate-thread deactivate  # release, allow normal sleep
caffeinate-thread status      # active | inactive | daemon not running
caffeinate-thread stop        # shut down the daemon
```

### Wrap a one-off command

```bash
caffeinate-thread run -- claude "refactor this module"
# caffeinate is active for the duration, then released automatically
```

---

## Shell integration (zsh / bash)

Source the integration script in your shell profile. It auto-detects common AI CLIs (`claude`, `copilot`, `aider`, `cursor`, `gh`, `llm`) and activates/deactivates around each invocation.

```bash
# Add to ~/.zshrc or ~/.bashrc
source ~/caffeinate-thread/integrations/shell_integration.sh
```

Or wrap individual commands manually:

```bash
caffeinate_run gh copilot suggest "write a dockerfile"
```

---

## Claude Code hooks

Add to `.claude/settings.json` so the daemon activates whenever Claude Code is processing and releases as soon as it stops:

```json
{
  "hooks": {
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "python3 ~/caffeinate-thread/integrations/claude_code_hooks.py activate"
          }
        ]
      }
    ],
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "python3 ~/caffeinate-thread/integrations/claude_code_hooks.py deactivate"
          }
        ]
      }
    ]
  }
}
```

---

## Run at login (launchd)

Create `~/Library/LaunchAgents/com.caffeinate-thread.plist`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>com.caffeinate-thread</string>
  <key>ProgramArguments</key>
  <array>
    <string>/usr/local/bin/caffeinate-thread</string>
    <string>daemon</string>
  </array>
  <key>RunAtLoad</key>
  <true/>
  <key>KeepAlive</key>
  <true/>
  <key>StandardOutPath</key>
  <string>/tmp/caffeinate-thread.log</string>
  <key>StandardErrorPath</key>
  <string>/tmp/caffeinate-thread.err</string>
</dict>
</plist>
```

```bash
launchctl load ~/Library/LaunchAgents/com.caffeinate-thread.plist
```

---

## Architecture

```
caffeinate_thread/
├── core.py    # CaffeinateThread — daemon=True thread, manages caffeinate subprocess
├── daemon.py  # CaffeinateDaemon (Unix socket server) + CaffeinateClient
└── cli.py     # caffeinate-thread CLI entry point

integrations/
├── shell_integration.sh   # zsh/bash preexec hooks
└── claude_code_hooks.py   # Claude Code UserPromptSubmit / Stop hooks
```

- The thread restarts `caffeinate` automatically if it dies unexpectedly.
- `atexit` ensures the caffeinate subprocess is killed if the daemon process exits.
- The socket is cleaned up on `SIGTERM`/`SIGINT` and normal exit.

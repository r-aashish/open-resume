#!/usr/bin/env bash
# Shell integration for caffeinate-thread.
#
# Add to ~/.zshrc or ~/.bashrc:
#   source ~/caffeinate-thread/integrations/shell_integration.sh

_ct_ensure_daemon() {
    caffeinate-thread status &>/dev/null || {
        caffeinate-thread daemon &>/dev/null &
        disown
        sleep 0.4
    }
}

# Manually wrap any command with caffeinate.
#   caffeinate_run my-long-command --arg
caffeinate_run() {
    _ct_ensure_daemon
    caffeinate-thread activate
    "$@"
    local rc=$?
    caffeinate-thread deactivate
    return $rc
}

# ── Zsh auto-detection ──────────────────────────────────────────────────────
if [[ -n "$ZSH_VERSION" ]]; then
    autoload -U add-zsh-hook

    _ct_preexec() {
        # Activate for known AI agent CLIs
        case "${1%% *}" in
            claude|copilot|aider|cursor|gh|llm)
                _ct_ensure_daemon
                caffeinate-thread activate 2>/dev/null
                ;;
        esac
    }

    _ct_precmd() {
        caffeinate-thread deactivate 2>/dev/null
    }

    add-zsh-hook preexec _ct_preexec
    add-zsh-hook precmd  _ct_precmd
fi

# ── Bash auto-detection ─────────────────────────────────────────────────────
if [[ -n "$BASH_VERSION" ]]; then
    _ct_bash_precmd() {
        caffeinate-thread deactivate 2>/dev/null
    }

    _ct_bash_debug() {
        # DEBUG trap fires before each command
        case "${BASH_COMMAND%% *}" in
            claude|copilot|aider|cursor|gh|llm)
                _ct_ensure_daemon
                caffeinate-thread activate 2>/dev/null
                ;;
        esac
    }

    trap '_ct_bash_debug' DEBUG
    PROMPT_COMMAND="${PROMPT_COMMAND:+$PROMPT_COMMAND; }_ct_bash_precmd"
fi

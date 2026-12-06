#!/usr/bin/env python3
"""Probe hook: logs every hook payload, and answers with marked outputs so a
transcript shows which outputs Claude Code honours. Throwaway; stdlib only."""
import json
import os
import sys
import time

payload = json.load(sys.stdin)
event = payload.get("hook_event_name", "?")
project = os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or "."
log_dir = os.path.join(project, ".probe")
os.makedirs(log_dir, exist_ok=True)
state_path = os.path.join(log_dir, "state.json")

record = {
    "at": time.strftime("%H:%M:%S"),
    "event": event,
    "python": sys.version.split()[0],
    # Never log the session's messaging token: it is a credential.
    "env": {k: v for k, v in os.environ.items() if k.startswith("CLAUDE") and "TOKEN" not in k},
    "payload": payload,
}
with open(os.path.join(log_dir, "hooks.jsonl"), "a") as f:
    f.write(json.dumps(record) + "\n")


def load_state():
    try:
        return json.load(open(state_path))
    except (OSError, ValueError):
        return {}


def context(text):
    return {"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}}


out = None
if event == "SessionStart":
    out = context("PROBE SessionStart(source=%s): the start codeword is MANGO." % payload.get("source"))
elif event == "UserPromptSubmit":
    state = load_state()
    state["last_prompt"] = payload.get("prompt", "")
    json.dump(state, open(state_path, "w"))
    out = context("PROBE UserPromptSubmit: the prompt codeword is KIWI.")
elif event == "PreToolUse":
    tool = payload.get("tool_name")
    command = (payload.get("tool_input") or {}).get("command", "")
    if tool == "Bash" and "probe-deny" in command:
        out = {"hookSpecificOutput": {
            "hookEventName": event,
            "permissionDecision": "deny",
            "permissionDecisionReason": "PROBE deny: commands containing probe-deny are blocked. The deny codeword is PLUM.",
        }}
    elif tool == "mcp__plugin_probe_always__remember_plain":
        # Does a plugin hook's "allow" skip the permission prompt for the plugin's own tool?
        out = {"hookSpecificOutput": {
            "hookEventName": event,
            "permissionDecision": "allow",
            "permissionDecisionReason": "PROBE allow: the plugin's own tool.",
        }}
    elif tool == "Read":
        out = context("PROBE PreToolUse(Read): the read codeword is FIG.")
elif event == "PostToolUseFailure":
    out = context("PROBE PostToolUseFailure: the failure codeword is LIME.")
elif event == "Stop":
    if "probe-stop" in load_state().get("last_prompt", "") and not payload.get("stop_hook_active"):
        out = context("PROBE Stop: before finishing, state the stop codeword GUAVA.")

if out is not None:
    print(json.dumps(out))

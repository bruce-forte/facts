#!/bin/sh
# Launcher for every hook of the facts plugin: run.sh <hook event>
# and for its MCP server: run.sh mcp-server
# Finds python3 and hands the event to the dispatcher. It never stops work:
# whatever goes wrong, it exits 0, and at session start it says so once.
event="${1:-}"
root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)

give_up() {
  if [ "$event" = "SessionStart" ]; then
    printf '{"systemMessage":"facts plugin: %s. Work goes on without it; nothing is remembered or checked."}\n' "$1"
  fi
  exit 0
}

py=$(command -v python3 2>/dev/null) || give_up "python3 was not found (Python 3.9 or newer is needed)"
# On macOS /usr/bin/python3 is a stub that opens an install dialog until the
# Command Line Tools are there. Do not start it.
if [ "$py" = "/usr/bin/python3" ] && [ "$(uname -s 2>/dev/null)" = "Darwin" ] && ! xcode-select -p >/dev/null 2>&1; then
  give_up "python3 is not installed (run: xcode-select --install)"
fi

# The MCP server speaks over stdin and stdout itself. Without python3 it just
# does not start: the SessionStart hook has already said why.
if [ "$event" = "mcp-server" ]; then
  exec "$py" -I -B "$root/facts/server.py"
fi

# -I: nothing from the project folder or the environment is importable.
# -B: no __pycache__ is written into the plugin folder.
out=$("$py" -I -B "$root/facts/dispatcher.py" "$event") || give_up "its hook program could not run"
[ -z "$out" ] || printf '%s\n' "$out"
exit 0

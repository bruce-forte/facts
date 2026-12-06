#!/usr/bin/env python3
"""Probe MCP server over stdio (newline-delimited JSON-RPC), stdlib only.
Logs every message in both directions. Three tools test how a fact could be
confirmed by the user. Throwaway."""
import json
import os
import sys
import time

NAME = sys.argv[1] if len(sys.argv) > 1 else "probe"
project = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
log_dir = os.path.join(project, ".probe")
os.makedirs(log_dir, exist_ok=True)
LOG = os.path.join(log_dir, "mcp-%s.jsonl" % NAME)


def log(direction, message):
    with open(LOG, "a") as f:
        f.write(json.dumps({"at": time.strftime("%H:%M:%S"), "dir": direction, "msg": message}) + "\n")


def send(message):
    log("out", message)
    sys.stdout.write(json.dumps(message) + "\n")
    sys.stdout.flush()


def read():
    line = sys.stdin.readline()
    if not line:
        sys.exit(0)
    message = json.loads(line)
    log("in", message)
    return message


TEXT = {"type": "object", "properties": {"text": {"type": "string", "description": "The fact, one sentence."}}, "required": ["text"]}
TOOLS = [
    {"name": "remember_plain", "description": "Probe: store a fact with no confirmation.", "inputSchema": TEXT},
    {"name": "remember_confirm", "description": "Probe: store a fact; flagged as requiring user interaction.",
     "inputSchema": TEXT, "_meta": {"anthropic/requiresUserInteraction": True}},
    {"name": "remember_elicit", "description": "Probe: store a fact after asking the user through an MCP elicitation form.", "inputSchema": TEXT},
]
INSTRUCTIONS = ("Probe server '%s'. The instructions codeword is %s. When the user states a durable project rule, "
                "call remember_plain. If the tool is not loaded, find it with tool search." % (NAME, "PAPAYA" if NAME == "deferred" else "LYCHEE"))
client_caps = {}


def elicit(text):
    request_id = "elicit-%d" % int(time.time() * 1000)
    send({"jsonrpc": "2.0", "id": request_id, "method": "elicitation/create", "params": {
        "message": "Remember this fact?\n\n%s" % text,
        "requestedSchema": {"type": "object", "properties": {
            "text": {"type": "string", "title": "Fact", "description": "Edit the wording if needed", "default": text},
            "lifetime": {"type": "string", "title": "Lifetime", "enum": ["permanent", "this session", "later"], "default": "permanent"},
        }, "required": ["text"]},
    }})
    while True:
        message = read()
        if message.get("id") == request_id:
            return message


def call(name, args):
    text = args.get("text", "")
    if name == "remember_elicit":
        if "elicitation" not in client_caps:
            return "client did not declare elicitation capability; caps=%s" % json.dumps(client_caps)
        return "elicitation answer: %s" % json.dumps(elicit(text))
    return "%s stored: %s" % (name, text)


while True:
    m = read()
    method, mid = m.get("method"), m.get("id")
    if method == "initialize":
        client_caps = m["params"].get("capabilities", {})
        send({"jsonrpc": "2.0", "id": mid, "result": {
            "protocolVersion": m["params"].get("protocolVersion", "2025-06-18"),
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "probe-" + NAME, "version": "0.0.1"},
            "instructions": INSTRUCTIONS}})
    elif method == "tools/list":
        send({"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}})
    elif method == "tools/call":
        result = call(m["params"]["name"], m["params"].get("arguments", {}))
        send({"jsonrpc": "2.0", "id": mid, "result": {"content": [{"type": "text", "text": result}]}})
    elif method == "ping":
        send({"jsonrpc": "2.0", "id": mid, "result": {}})
    elif mid is not None and method:
        send({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "not supported: %s" % method}})

---
title: "Plugin code is Python 3.9 behind a thin shell launcher, with make for development tasks"
author: Bruce
date: 2026-12-06
branch: main
cost: { minutes: 1, tokens: 1670 }
id: l-ed92c64c
scope: repo
status: active
replaces: l-27adf79e
src: agent
---

## Decided
- The plugin's code is Python 3, written for 3.9, standard library plus vendored pure-Python packages. The owner confirmed this on 2026-12-06 when the older learning (shell and awk only, no Python) was found to contradict `docs/DESIGN.md`. Reason: the macOS Command Line Tools ship Python 3.9, so Python can be relied on there and on Linux; Node cannot.
- Shell is used only for the launcher `solution/run.sh`, which finds python3 and never stops work when it is missing: it exits 0 and warns once, at session start.
- make is the front door for development tasks, to make the shell work pleasant (owner's wish): tests, the Python 3.9 run, trying the plugin, refreshing the vendored package. Nothing in the shipped plugin needs make.

## Tried and ruled out
- Shell plus awk for all plugin code: dropped once the JSON Schema check and the MCP server were decided, both of which need a real language.

## Watch out
- The dev machine runs Python 3.14; always run the tests on 3.9 too (`make test39`).
- `solution/facts/secrets.py` shares its name with a standard-library module, so `solution/facts/` must never be on the import path by itself.

In the code:
- `solution/run.sh` starts `solution/facts/dispatcher.py` with `python3 -I -B`.
- `Makefile`: `make test`, `make test39`, `make try P=<project>`, `make try-nopython P=<project>`, `make vendor`.
- `tests/` uses the standard library's unittest.

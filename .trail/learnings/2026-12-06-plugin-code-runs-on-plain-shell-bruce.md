---
title: "Plugin code runs on plain shell, since Node and Python are not guaranteed"
author: Bruce
date: 2026-12-06
standing: true
id: l-27adf79e
scope: repo
status: active
src: init-sessions
---

## Decided
- Target is Linux and macOS defaults. Node ships nowhere, and the dev machine has everything installed so it is not representative. Chose shell plus awk, with make for dev and test tasks.
- In the code: Write hooks in POSIX shell/awk; don't assume node, python, jq or sqlite. Use a Makefile for test/dev targets.

_From past Claude sessions here, Dec 5._

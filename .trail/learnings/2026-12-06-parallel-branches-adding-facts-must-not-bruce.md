---
title: Parallel branches adding facts must not cause merge conflicts
author: Bruce
date: 2026-12-06
standing: true
id: l-f9febce0
scope: repo
status: active
src: init-sessions
---

## Decided
- Trail-Code experience showed one append-only file conflicts whenever two branches both add facts. Chose to keep single file and use git union merge with random event ids.
- In the code: Plugin writes `.facts/.gitattributes` with `merge=union` for the JSONL. Event ids must be random, not sequential counters.

_From past Claude sessions here, Dec 5._

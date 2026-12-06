---
title: "Temporary remarks like 'for now' expire at session end"
author: Bruce
date: 2026-12-06
standing: true
id: l-124ffb36
scope: repo
status: active
src: init-sessions
---

## Decided
- The goal is not recording non-facts. A remark with a temporary marker and no stated end should not become a durable fact.
- In the code: Detect temporary markers (for now, today, this time) and store the fact session-scoped with built-in self-destruct metadata.

_From past Claude sessions here, Dec 5._

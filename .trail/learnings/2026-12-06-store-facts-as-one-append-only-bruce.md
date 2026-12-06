---
title: "Store facts as one append-only log in the project's own hidden folder"
author: Bruce
date: 2026-12-06
standing: true
id: l-b2d60bd0
scope: repo
status: active
src: init-sessions
---

## Decided
- Plugin data dir is deleted on uninstall and differs between install modes. SQLite was dropped: no runtime guaranteed, native modules can't build, binary not reviewable in git.
- In the code: Store in `.facts/` at project root as a single JSONL event log plus generated markdown. No SQLite, no native modules. Plugin name `facts`.

_From past Claude sessions here, Dec 5._

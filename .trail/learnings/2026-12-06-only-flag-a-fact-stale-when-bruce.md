---
title: Only flag a fact stale when its code is surely gone
author: Bruce
date: 2026-12-06
standing: true
id: l-d917afc9
scope: repo
status: active
src: init-sessions
---

## Decided
- Trail-Code found fuzzy staleness signals were almost all false (9 of 10). Renames are followed automatically, content changes only produce a soft note.
- In the code: Hard flag plus dialog only if path is gone after rename-follow fails, or the anchored symbol is gone. Changed content gives a soft note at recall.

_From past Claude sessions here, Dec 5._

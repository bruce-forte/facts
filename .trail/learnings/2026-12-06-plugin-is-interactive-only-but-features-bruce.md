---
title: "Plugin is interactive-only, but features must work without dialogs where possible"
author: Bruce
date: 2026-12-06
standing: true
id: l-de2cbae5
scope: repo
status: active
src: init-sessions
---

## Decided
- Early design assumed headless runs might occur. The user later confirmed only interactive sessions, so dialogs are allowed, which reshaped how lessons and doubtful facts are admitted.
- In the code: Lessons with evidence become active; otherwise ask. Doubtful candidates get a dialog with a 'later' option, capped at 3 unsolicited dialogs per session, the rest go to pending.

_From past Claude sessions here, Dec 5._

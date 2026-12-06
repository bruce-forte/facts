---
title: Block a repeated rule violation only when it is mechanically detectable
author: Bruce
date: 2026-12-06
standing: true
id: l-1c49445d
scope: repo
status: active
src: init-sessions
---

## Decided
- The spec wants a hard deny after a rule keeps being broken. Violations can only be detected for rules with a matcher such as a path glob, command pattern or forbidden text.
- In the code: Auto-deny after 2 violations, only for facts with matcher fields. Validate matchers on write. No fuzzy or semantic blocking.

_From past Claude sessions here, Dec 5._

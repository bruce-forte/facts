# Roadmap

Design decisions and their reasons: [research/ideas-vs-requirements.md](./research/ideas-vs-requirements.md).

## MVP

Not planned in detail yet. Scope agreed: the six acceptance rows and the no-secrets rule from [INSTRUCTIONS.md](./INSTRUCTIONS.md), one fact type handled by `RulesStrategy`.

## After the MVP

Items deferred during the design interview on 2026-12-05:

- **Expiry through `gh`.** Local git ancestry cannot see a squash merge. `gh pr view` can, but it is a network call that the README must explain. Until then, such conditions become a session-start question.
- **Haiku gate judge.** A second-opinion model that sorts durable facts from one-off remarks, plugged in behind the gate interface (a mod's `$.model.complete` is the candidate route).
- **`GuidelinesStrategy`.** Long guideline files with Do / Don't examples, injected as pointers.
- **`OntologyStrategy`.** Deterministic domain checks. Research ruled out OWL; ast-grep rules or generated tests are the candidates.

From the spec's own extension list:

- Turn a command that keeps failing into an instruction, not only what the person types.
- Retire instructions that never matter.
- Replay a corrected moment with and without an instruction, and keep it only if the outcome changes.
- Back an instruction with a check, such as a test or a lint rule, where one fits.

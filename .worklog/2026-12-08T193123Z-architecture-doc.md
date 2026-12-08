- **Their words:**

  > What we're missing is a description of the architecture, and the accompanying diagrams: one of the system components, and one showing the workflow(s) that we support. Please add these to @docs/ARCHITECTURE.md /grill-me if something is unclear

  (answers in the question dialog:)

  > Mermaid in the markdown (Recommended)

  > Lifecycle + one sequence each (Recommended)

- **What I did:** I asked two questions, one at a time: the format of the diagrams and how to draw the workflows; they took the recommended answer both times. I wrote `docs/ARCHITECTURE.md`: the principles, a component diagram with a table of what each file is for, how the two processes share one folder, what each hook event does, a small diagram of how an event is written and folded, a state diagram of a fact's life, and one sequence diagram for each of the six workflows, then extension points and limits. I checked the claims against the code (hook wiring, module imports, launcher). I rendered all nine diagrams with a Mermaid renderer that was already on this machine: all nine drew without an error, and I looked at two of the pictures. I linked the new file from the README, the handoff and the design. `./check` shows no FAIL. I did not commit.
- **Files changed:** `docs/ARCHITECTURE.md`, `README.md`, `docs/HANDOFF.md`, `docs/DESIGN.md`, this entry.
- **Where it stands:** done, not committed, together with the doc corrections of the reply before. Waiting for their word to commit.

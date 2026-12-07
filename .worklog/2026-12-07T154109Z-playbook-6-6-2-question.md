# Question on playbook step 6.6.2

- **Their words:**
  - "In 6.6.2 (PLAYBOOK) I got this result:
    ```
    [pasted: a Claude Code session transcript, about 17 lines: `remember` called with forbid "export default", refused because it does not stand in the quote, called again without it and saved]
    ```
    is this what we expect? It tried to add a forbid (which makes sense), but it is not my own wording (which also makes sense)"

- **What I did:**
  - I answered that this is the expected behaviour: the rule was saved with no `It forbids` part, as step 6.6.2 says, and the refused first call is the gate keeping Claude from choosing what blocks.
  - I added one sentence to step 6.6.2 of the playbook saying that the refused first call may appear.
  - They told me they ran step 6.6.2 and pasted what they saw. I do not know whether they ran the other M6 steps.

- **Files changed:**
  - docs/PLAYBOOK.md

- **Where it stands:** done for this question. M6 is still not committed, and the rest of the M6 demo has not been reported.

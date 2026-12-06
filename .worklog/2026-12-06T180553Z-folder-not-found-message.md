# "Folder not found" message

**Their words:**

> We should handle if the folder doesn't work with an appropriate error message, like "Folder not found"

**What I did:**

- I changed `try-plugin` so a folder that does not exist gives "Folder not found: <path>" instead of the usage text; with no argument it still prints the usage text.
- I changed the message in the Makefile's `try` and `try-nopython` targets to the same words.
- I ran both cases and `./check`.

**Files changed:**

- try-plugin
- Makefile

**Where it stands:** done. The M0 demo is still waiting for them. Nothing is committed.

- **Their words:**

  > In 2.1 claude correctly ran build:css, but I see no facts call (or any mention of facts), is this OK?

- **What I did:** I read the transcript of their newest session in the TodoMVC project, without changing anything there. The plugin added the build lesson to their prompt "Build the project" through its hook, and Claude ran `npm run build:css` first because of it. Bringing a fact back is silent by design: no tool call and no line for the person. I told them so, and added to step 2.1 of `docs/DEMO.md` a follow-up question that makes it visible, plus a sentence to say. I did not run that follow-up. I did not commit.
- **Files changed:** `docs/DEMO.md`, this entry.
- **Where it stands:** done for the question. Waiting for them: the rest of the dry run. The script changes (1.4, 2.1) are not committed.

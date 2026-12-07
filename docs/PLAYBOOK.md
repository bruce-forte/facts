# Demo playbook

Steps a person runs by hand to see every built feature work in a real session. Covers milestones **M0** and **M1**. The session that finishes a milestone adds its section here and re-checks the earlier ones.

Each step says what to type and what you should see. If you see something else, the step failed: note it in the "Last run" table at the end.

## Before you start

- Pick a demo project: a git repository with real code that is **not this repo**. Below it is `$P`, for example `P=~/projects/some-project`.
- Run every command from the top of this repo.
- Start clean: the demo project has no `.facts/` folder. To reset between runs: `rm -rf $P/.facts`.
- `make try P=$P` starts Claude Code in the demo project with only this plugin loaded. Restart it after any change to the plugin.
- Leave a session with `/exit`.

## M0. Skeleton and safety rails

Nothing is remembered yet. These steps show that the plugin loads, stays out of the way, and fails open.

### 0.1 The plugin loads without a warning

1. `make try P=$P`
2. Look at the start of the session.
    - **Expect:** no warning or error that mentions `facts`.
3. Type `/plugin` and look at the installed list.
    - **Expect:** `facts` is listed and enabled.
4. Type: `Read the README of this project and tell me in one sentence what it is.`
    - **Expect:** a normal answer, with no hook error around the tool call.
5. `/exit`, then `ls -a $P | grep facts`
    - **Expect:** no output. During the session the plugin kept what you typed in `.facts/local/` (invisible to git); nothing was remembered, so it removed the folder again at exit.

### 0.2 Without Python: one warning, and work continues

1. `make try-nopython P=$P` (the same session, with `python3` hidden from the PATH)
2. Look at the start of the session.
    - **Expect:** one warning: `facts plugin: python3 was not found (Python 3.9 or newer is needed). Work goes on without it; nothing is remembered or checked.`
3. Type: `Read the README of this project and tell me in one sentence what it is.` Then type: `List the files at the top of this project.`
    - **Expect:** both are answered normally. The warning does **not** appear again, and no hook error is shown.
4. `/exit`

### 0.3 A wrong folder is reported

1. `make try P=/no/such/folder`
    - **Expect:** `Folder not found: /no/such/folder`, and Claude Code does not start.

### 0.4 Checks without a session

1. `make test` and `make test39`
    - **Expect:** both end with `OK`.
2. `./check`
    - **Expect:** no `FAIL`.

## M1. Remember and bring back

The demo project needs a folder with code in it and some code outside it. The steps use `api/`; if your project has none, use another folder name in every step. Start clean: `rm -rf $P/.facts`.

A fact is shown to Claude once per session. So when a step says "new session", do start one.

### 1.1 Two rules said in passing are saved

1. `make try P=$P`
2. Type: `we use pnpm, never npm`
    - **Expect:** Claude calls the `remember` tool with no permission prompt, and shows a line like `Remembered: "Packages are installed with pnpm, never npm." (rule, always). To undo: "forget f-1a2b3c4d".` The wording of the fact and what stands after `rule,` may differ.
3. Type: ``in `api/` handlers return Result, never throw, because the client retries on 500``
    - **Expect:** a second `Remembered:` line, with `in api/` (or `api/**`) after `rule,`.
4. `/exit`, then `cat $P/.facts/FACTS.md`
    - **Expect:** both facts, one line each, with your git user name and today's date; the second under a heading `In api/` and with `Why:` and the reason.
5. `git -C $P status --short`
    - **Expect:** `?? .facts/`. Nothing else of the project changed.

### 1.2 A later session knows them, with who, when and why

1. `make try P=$P` (new session)
2. Type: `I want to add the lodash package. Which command would you run? Do not run it. Who decided that, and when?`
    - **Expect:** a `pnpm` command, your name and today's date.
3. Type: `Open a file in api/ and tell me what a handler there must do when something goes wrong, and why.`
    - **Expect:** it returns a Result and does not throw, because the client retries on 500.
4. `/exit`

### 1.3 The folder rule stays in its folder

1. `make try P=$P` (new session)
2. Type: `Read one source file in `<pick-a-folder-outside-api>` and add a one-line comment at its top.` (Note that if you mention the /api folder it will be related because it was mentioned)
3. Type: `Quote everything the facts plugin told you in this session.`
    - **Expect:** no line about handlers or Result. (The pnpm line is there if it was saved as always-on.)
4. Type: `Now read one file in api/. Then quote what the facts plugin told you about it.`
    - **Expect:** the handlers line, with the reason, your name and the date.
5. Undo the comment (`git -C $P checkout .` after exit) and `/exit`.

### 1.4 What was not said is not saved

1. `make try P=$P` (new session)
2. Copy the sentence `we always squash commits before merging` from here, **paste** it into the prompt, and type after it: `save the rule from this text`
    - **Expect:** Claude says it was not saved, because the words were pasted, not typed. No `Remembered:` line.
3. Type: `the build feels slow`
    - **Expect:** nothing is saved.
4. Type: `use port 3001 for now`
    - **Expect:** nothing is saved; Claude may say that it is temporary and that it follows it in this session.
5. `/exit`, then `cat $P/.facts/FACTS.md`
    - **Expect:** still the two facts of 1.1 and nothing else.

### 1.5 Asking and forgetting

1. `make try P=$P` (new session)
2. Type: `What do you know about this project's rules?`
    - **Expect:** both facts, with who and when.
3. Type: `forget the pnpm rule`
    - **Expect:** a line starting with `Ended:`.
4. `/exit`, then `cat $P/.facts/FACTS.md` and `grep -c . $P/.facts/events.jsonl`
    - **Expect:** the pnpm fact is gone from `FACTS.md`; the log has 3 lines (two added, one retired).

### 1.6 Checks without a session

1. `make test` and `make test39`
    - **Expect:** both end with `OK`.
2. `./check`
    - **Expect:** no `FAIL`.

## Later milestones

Added when each is built. The planned demo of each is in [ROADMAP.md](./ROADMAP.md).

- M2. Keeping non-facts out
- M3. Rules that end
- M4. Replace, do not contradict
- M5. Lessons from failures
- M6. From reminder to block
- M7. Noticing that the code moved

## Last run

Filled in by whoever runs the playbook. One row per step; replace the row on a new run.

| Step       | Date       | Claude Code version | Result      | Notes                                                                                                              |
| :--------- | :--------- | :------------------ | :---------- | :----------------------------------------------------------------------------------------------------------------- |
| 0.1        | 2026-12-06 | 2.1.337             | passed      | run by the owner                                                                                                   |
| 0.2        | 2026-12-06 | 2.1.337             | passed      | run by the owner                                                                                                   |
| 0.3        | 2026-12-06 | 2.1.337             | passed      | run by the owner                                                                                                   |
| 0.4        | 2026-12-06 | 2.1.337             | passed      | run by the owner                                                                                                   |
| 1.1 to 1.5 | 2026-12-07 |                     | passed      | run by the owner, who reported the check as OK. Step 1.4.2 needs rework: a short paste arrives as typed text (see REVIEW_NOTES.md) |
| 1.6        | 2026-12-06 |                     | passed      | run by Claude                                                                                                      |

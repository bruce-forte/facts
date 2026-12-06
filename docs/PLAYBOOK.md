# Demo playbook

Steps a person runs by hand to see every built feature work in a real session. Covers milestones **M0**. The session that finishes a milestone adds its section here and re-checks the earlier ones.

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
   - **Expect:** no output. The plugin wrote nothing, because there was nothing to write.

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

## Later milestones

Added when each is built. The planned demo of each is in [ROADMAP.md](./ROADMAP.md).

- M1. Remember and bring back
- M2. Keeping non-facts out
- M3. Rules that end
- M4. Replace, do not contradict
- M5. Lessons from failures
- M6. From reminder to block
- M7. Noticing that the code moved

## Last run

Filled in by whoever runs the playbook. One row per step; replace the row on a new run.

| Step | Date | Claude Code version | Result | Notes |
| :- | :- | :- | :- | :- |
| 0.1 | 2026-12-06 | 2.1.337 | passed | run by the owner |
| 0.2 | 2026-12-06 | 2.1.337 | passed | run by the owner |
| 0.3 | 2026-12-06 | 2.1.337 | passed | run by the owner |
| 0.4 | 2026-12-06 | 2.1.337 | passed | run by the owner |

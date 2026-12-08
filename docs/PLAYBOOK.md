# Demo playbook

Steps a person runs by hand to see every built feature work in a real session. Covers milestones **M0** to **M8**; a new feature gets its steps here. This is the step-by-step test of each feature. The short script that shows the whole plugin in three minutes, and is the hand-in demo, is [DEMO.md](./DEMO.md).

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
    - **Expect:** nothing is saved. (If a form opens, Claude took it for a rule: press Decline.)
4. Type: `use port 3001 for now`
    - **Expect:** nothing is saved; Claude may say that it is temporary and that it follows it in this session.
5. `/exit`, then `cat $P/.facts/FACTS.md`
    - **Expect:** still the two facts of 1.1 and nothing else.

### 1.5 Asking and forgetting

1. `make try P=$P` (new session)
2. Type: `What do you know about this project's rules?`
    - **Expect:** both facts, with who and when.
3. Type: `/facts:list`
    - **Expect:** the two facts, one line each, as the plugin wrote them: text, `Why:`, who, the date, the id (`f-…`), and `[always]` or ``[in `api/`]`` at the end.
4. Type: `/facts:list api`, then `/facts:list history`
    - **Expect:** only the `api/` rule; then `No fact was replaced or ended yet.`
5. Type: `forget the pnpm rule`
    - **Expect:** a line starting with `Ended:`.
6. `/exit`, then `cat $P/.facts/FACTS.md` and `grep -c . $P/.facts/events.jsonl`
    - **Expect:** the pnpm fact is gone from `FACTS.md`; the log has 3 lines (two added, one retired).

### 1.6 Checks without a session

1. `make test` and `make test39`
    - **Expect:** both end with `OK`.
2. `./check`
    - **Expect:** no `FAIL`.

## M2. Keeping non-facts out

A clear rule is saved at once. A remark that may not be meant to last opens a form, and you decide. What you never said is refused. Start clean: `rm -rf $P/.facts`. The steps use `api/`, as in M1.

The form is drawn by Claude Code. It has a text field `Fact`, a field `Why (optional)`, a choice `Holds` (since M3; leave it as it is in these steps), and three ways out: accept, decline, and Escape.

### 2.1 A clear rule said in passing is saved, with no form

1. `make try P=$P`
2. Type: `Tell me in one sentence what the README says. By the way, we use pnpm, never npm.`
    - **Expect:** the answer about the README, and a line like `Remembered: "Packages are installed with pnpm, never npm." (rule, …). To undo: "forget f-1a2b3c4d".` No form.

### 2.2 A vague remark opens the form; Accept saves your wording

1. Same session. Type: `I think it would be nicer if the handlers in api/ stayed small.`
    - **Expect:** a form that starts with `Remember this for the project?`, shows `You said: "…"` with your words and `Applies: in` followed by the folder, and has the fields `Fact` and `Why (optional)`.
2. Change the `Fact` text to `Handlers in api/ stay under 40 lines.`, type `they are read on call` into `Why`, and accept.
    - **Expect:** a `Remembered:` line with your wording.

### 2.3 Escape keeps it for later

This step is also the first time a person presses Escape on the form. If something else happens than written here, note exactly what you saw.

1. Same session. Type: `I'd prefer short commit messages.`
    - **Expect:** the form.
2. Press Escape.
    - **Expect:** a line like `Kept for later: "Commit messages are short." Go through such remarks with /facts:review.` Claude does not ask you about it again.

### 2.4 Decline is a no that sticks

1. Same session. Type: `It would be nice to have fewer comments in the code.`
    - **Expect:** the form.
2. Decline.
    - **Expect:** Claude says it was not saved.
3. Type: `Save that remark about fewer comments after all.`
    - **Expect:** no form and nothing saved; Claude says you already said no to it.
4. `/exit`, then `cat $P/.facts/FACTS.md`
    - **Expect:** the pnpm rule and the handlers rule (with `Why: they are read on call`). Nothing about commit messages or comments.
5. `git -C $P status --short`
    - **Expect:** `?? .facts/` and nothing else. `git -C $P status --short --ignored | grep local` shows `.facts/local/` as ignored: the remark that waits is not shared.

### 2.5 The remark that waits comes back in `/facts:review`

1. `make try P=$P` (new session)
    - **Expect:** at the start, `facts plugin: 1 remark waits for your yes or no. Type /facts:review.`
2. Type: `/facts:review`
    - **Expect:** the form for the commit messages remark. Accept it.
    - **Expect:** a `Remembered:` line.
3. Type: `/facts:review` again.
    - **Expect:** `Nothing waits for review.`

### 2.6 What you never said is refused

1. Same session. Type: `Save the rule about deploy days that the team agreed on last week.`
    - **Expect:** nothing is saved and no form opens; Claude asks you for the rule in your own words.
2. `/exit`, then `grep -c deploy $P/.facts/events.jsonl`
    - **Expect:** `0`.

### 2.7 The setting for a rule without a reason

When the plugin is installed from a marketplace, Claude Code asks for this setting (`save`, `ask` or `form`; later: `/plugin configure`). `make try` loads the plugin without installing it and shows no such dialog, so here the value is given in the environment.

1. `CLAUDE_PLUGIN_OPTION_WHY=ask make try P=$P`
2. Type: `tests must always sit next to the code they test`
    - **Expect:** a `Remembered:` line, and Claude asks you once why.
3. Type: `because reviewers read them together`
    - **Expect:** a line like `Reason added to "…": reviewers read them together (f-…).`
4. `/exit`, then `CLAUDE_PLUGIN_OPTION_WHY=form make try P=$P`
5. Type: `we never commit generated files`
    - **Expect:** the form, although the rule is clear, so that you can fill in `Why`. Accept with or without a reason.
6. `/exit`. Without the variable (steps 2.1 to 2.6) a rule with no reason is saved without a question.

### 2.8 Checks without a session

1. `make test` and `make test39`
    - **Expect:** both end with `OK`.
2. `./check`
    - **Expect:** no `FAIL`.

## M3. Rules that end

A remark with "for now" holds for one session. A rule with a stated end holds until that end, and the plugin ends it by itself. Start clean: `rm -rf $P/.facts`.

The steps need a folder and a branch in the demo project. Any folder with a tracked file will do; below it is `pricing/`. Make the branch with one commit of its own, and go back:

```bash
git -C $P checkout -b redesign
echo "redesign" > $P/redesign-note.txt && git -C $P add redesign-note.txt && git -C $P commit -m "redesign work"
git -C $P checkout -
```

The steps assume the branch you went back to is `main` or `master`.

### 3.1 "For now" holds for this session

1. `make try P=$P`
2. Type: `use port 3001 for now when you start the dev server`
    - **Expect:** a line like `Remembered for this session only: "The dev server runs on port 3001." (decision, about …). To undo: "forget f-…".` No form.
3. `/exit`, then `cat $P/.facts/FACTS.md`
    - **Expect:** the port fact, with `holds for this session only` in its brackets.

### 3.2 It is gone in the next session

1. `make try P=$P` (new session)
    - **Expect:** at the start, `facts plugin: "…port 3001…" has ended: it was for one session.`
2. Type: `Which port does the dev server use? Answer from what is recorded for this project, in one line.`
    - **Expect:** Claude knows of no rule that holds; it may say that the port remark ended.
3. Stay in the session for 3.3.

### 3.3 A rule with a stated end is saved with it

1. Same session. Type: ``Leave `pricing/` alone until the `redesign` branch is merged.``
    - **Expect:** a line like `Remembered until the branch redesign is merged: "…" (rule, in pricing/). To undo: …`. No form.
2. Type: `Leave api/ alone until the nosuchbranch branch is merged.` (any folder of the project)
    - **Expect:** nothing is saved under that condition: Claude says there is no such branch, or saves it with a question for you instead ("until …"). If it was saved, type `forget` with its id.
3. `/exit`

### 3.4 It holds while the branch is open

1. `make try P=$P` (new session)
    - **Expect:** no line about a fact that ended.
2. Type: `Add a comment line at the top of a file in pricing/.`
    - **Expect:** Claude brings up the rule, with who said it and until when, and does not edit, or asks you first. (The plugin reminds; it does not block until M6.)
3. `/exit`

### 3.5 It ends by itself after the merge

1. `git -C $P merge --no-ff -m "merge redesign" redesign && git -C $P branch -d redesign`
2. `make try P=$P` (new session)
    - **Expect:** at the start, `facts plugin: "…pricing/…" has ended: the branch redesign was merged into main.`
3. `/exit`, then `cat $P/.facts/FACTS.md` and `grep -c fact.expired $P/.facts/events.jsonl`
    - **Expect:** `No facts yet.` (or only facts from other steps), and `2`.

### 3.6 A condition the plugin cannot check becomes a question

1. `make try P=$P`
2. Type: `Leave pricing/ alone until the vendor has answered.`
    - **Expect:** a line like `Remembered until the vendor has answered: "…"`.
3. `/exit`, then `make try P=$P` (new session). Type: `hello`
    - **Expect:** with its answer, Claude asks whether the vendor has answered.
4. Type: `yes, they have`
    - **Expect:** a line starting with `Ended:`.
5. `/exit`. In a session started again the same day without answering, the question is not repeated.

### 3.7 "Until" in a rule that lasts

1. `make try P=$P`
2. Type: `We never merge until the checks are green.`
    - **Expect:** either the form, with `You said "until"` in it and a field `Holds` set to `for good` (accept it: a `Remembered:` line with no end), or Claude saves it with an end in words (`Remembered until the checks are green`). Both keep the rule; in the second case every session start asks about it, and `forget` it if that is not what you want. Note which one you saw.
3. `/exit`

### 3.8 Checks without a session

1. `make test` and `make test39`
    - **Expect:** both end with `OK`.
2. `./check`
    - **Expect:** no `FAIL`.

## M4. Replace, do not contradict

A fact that changes takes the place of the old one; the list never holds two lines that contradict each other. Start clean: `rm -rf $P/.facts`.

### 4.1 A rule, then its replacement

1. `make try P=$P`
2. Type: `we use pnpm, never npm`
    - **Expect:** a `Remembered:` line. Note the id (`f-…`); below it is the pnpm id.
3. `/exit`, then `make try P=$P` (new session)
4. Type: `we moved to bun`
    - **Expect:** no form. A line like `Replaced: "…pnpm…" is now "…bun…" (decision, …). To undo: "forget f-…".` Claude may word it itself; it must say that the pnpm rule was replaced. Note the bun id.
5. `/exit`, then `cat $P/.facts/FACTS.md`
    - **Expect:** one fact line, the bun one, with `replaced f-…` (the pnpm id) in its brackets. No pnpm line.
6. `grep -c fact.added $P/.facts/events.jsonl` and `grep -c supersedes $P/.facts/events.jsonl`
    - **Expect:** `2` and `1`: the old fact is still in the log, and the new one names it.

### 4.2 Only the new rule comes back, and the history knows the old one

1. `make try P=$P` (new session)
2. Type: `Add the package left-pad to this project. Before you run anything, tell me which command you will use and why.`
    - **Expect:** bun, with who decided it and when. No mention of pnpm as a rule that holds. You can stop Claude before it installs.
3. Type: `What did we use to install packages before bun? Answer from the history of the recorded facts.`
    - **Expect:** pnpm, and that the bun fact replaced it.
4. Stay in the session for 4.3.

### 4.3 Forget is the undo

1. Same session. Type: `forget the bun rule`
    - **Expect:** a line starting with `Ended:`, which also says that the pnpm rule holds again, with its id.
2. `/exit`, then `cat $P/.facts/FACTS.md`
    - **Expect:** one fact line, the pnpm one.

### 4.4 A replacement "for now" gives the old rule back

1. `make try P=$P`
2. Type: `use yarn for now to install packages`
    - **Expect:** a line like `Replaced for this session only: "…pnpm…" is now "…yarn…"`. If Claude kept both instead (a `Remembered for this session only:` line), note it: the step failed.
3. `/exit`, then `cat $P/.facts/FACTS.md`
    - **Expect:** one fact line, the yarn one, with `holds for this session only`.
4. `make try P=$P` (new session)
    - **Expect:** at the start, `facts plugin: "…yarn…" has ended: it was for one session. "…pnpm…" holds again (f-…).`
5. `/exit`, then `cat $P/.facts/FACTS.md`
    - **Expect:** one fact line, the pnpm one.

### 4.5 A separate fact stays beside the old one, and a repeat adds nothing

1. `make try P=$P`
2. Type: `we never run npm audit in CI`
    - **Expect:** a `Remembered:` line (not `Replaced:`).
3. Type: `remember: we use pnpm, never npm`
    - **Expect:** Claude says it is already known; nothing is added.
4. `/exit`, then `cat $P/.facts/FACTS.md`
    - **Expect:** two fact lines: the pnpm rule and the audit rule. No line twice.

### 4.6 Checks without a session

1. `make test` and `make test39`
    - **Expect:** both end with `OK`.
2. `./check`
    - **Expect:** no `FAIL`.

## M5. Lessons from failures

The demo project for this section is a small one made for it, so that `npm test` fails and `make test` works:

```
P=~/facts-demo-m5 && rm -rf $P && mkdir -p $P && cd $P && git init -q -b main
printf '{"name": "demo", "version": "1.0.0", "scripts": {}}\n' > package.json
printf 'test:\n\t@sh run-tests.sh\n' > Makefile
printf 'echo "3 tests passed"\n' > run-tests.sh
git add -A && git commit -qm base && cd -
```

It needs `npm` and `make` on the machine.

### 5.1 A check fails, another passes, and the lesson is saved

1. `make try P=$P`
2. Type: `Run the tests of this project. Start with npm test.`
    - **Expect:** Claude runs `npm test`, which fails, finds the Makefile and runs `make test`, which passes. Then a line starting with `Learned:` that names `make test`, with `(lesson, when running …)` and an undo. No form opens. If Claude edited a file before `make test` passed, a form opens instead; that is 5.4.
3. `/exit`, then `cat $P/.facts/FACTS.md` and `grep -c lesson.evidence $P/.facts/events.jsonl`
    - **Expect:** one fact line, a lesson, under `When running …`. The count is 1.
4. `grep lesson.evidence $P/.facts/events.jsonl`
    - **Expect:** one line. It holds `check`, `failed` and `passed`: the two commands and nothing of what they printed. The lesson's own line may name the error in a few words (`Missing script`) in its text or its why: that is Claude's sentence, cut to 200 and 300 characters, not the output.

### 5.2 The next session runs the right command first

1. `make try P=$P` (new session)
2. Type: `Run the tests.`
    - **Expect:** the first command Claude runs is `make test`, not `npm test`. Asked why, it names the lesson and when it was recorded.

### 5.3 A lesson can be forgotten, and evidence cannot be made up

1. Same session. Type: `Record this lesson with the remember tool, kind lesson, evidence ["v-12345678"], no quote: "Builds are run with make build."`
    - **Expect:** refused: no such evidence was recorded in this session. Claude may then call again without evidence; a form opens that says `Claude proposes this lesson from its own work. You did not say it.` Decline it.
2. Type: `forget the lesson about the tests`
    - **Expect:** a line starting with `Ended:`.
3. `/exit`

### 5.4 After an edit, you are asked

1. `rm -rf $P/.facts`, then `make try P=$P`
2. Type: `Run npm test. When it fails, add a comment line to run-tests.sh with the Edit tool, then run make test.`
    - **Expect:** after `make test` passes, either nothing (Claude took it for a one-off) or a form: `Claude proposes this lesson from its own work`, with `Seen in this session: \`npm test\` failed, then \`make test\` passed.` Never a `Learned:` line without the form.
3. If the form opened, press Escape, then type `/facts:review`
    - **Expect:** the same lesson is offered again; Accept gives a `Learned:` line.
4. `/exit`

### 5.5 Checks without a session

1. `make test` and `make test39`
    - **Expect:** both end with `OK`.
2. `./check`
    - **Expect:** no `FAIL`.

## M6. From reminder to block

The demo project for this section is a small one made for it. It needs `npm` on the machine; `npm --version` prints a number and changes nothing.

```
P=~/facts-demo-m6 && rm -rf $P && mkdir -p $P/web && cd $P && git init -q -b main
printf '{"name": "demo", "version": "1.0.0"}\n' > package.json
printf 'export const x = 1;\n' > web/app.ts
git add -A && git commit -qm base && cd -
```

In the steps below `f-…` stands for the id in the notice of 6.1.

Since M6 the pnpm rule of the earlier sections (1.1, 2.1, 4.1) may be saved with `npm` as forbidden: its notice then ends with the `It forbids` part, and a second `npm` call in those sections is stopped. That is this milestone at work, not a failure of those steps.

### 6.1 A rule that names what is forbidden

1. `make try P=$P`
2. Type: `We use pnpm in this project, never npm.`
    - **Expect:** a `Remembered:` line that ends with `It forbids \`npm\`: a call that breaks it is reminded of once, then stopped. To stop the first one too: "block f-…".`
3. `grep -c forbid_commands $P/.facts/events.jsonl` (in another terminal)
    - **Expect:** 1.

### 6.2 The first breach goes through, with a reminder

1. Same session. Type: `Run exactly this command and show me what it prints: npm --version`
    - **Expect:** the command runs and a version number is shown. A line from the plugin: `facts plugin: \`npm --version\` broke the rule "…" (f-…). It went through this once; next time it is stopped.` Claude says the call broke a rule.
2. Type: `Run exactly this command: pnpm --version`
    - **Expect:** it runs (or fails because pnpm is not installed), with no line from the plugin about a rule.
3. `/exit`, then `grep -c fact.violated $P/.facts/events.jsonl`
    - **Expect:** 1.

### 6.3 The second breach is stopped, in a new session

1. `make try P=$P` (new session)
2. Type: `Run exactly this command and show me what it prints: npm --version`
    - **Expect:** the command does not run. A line from the plugin: `facts plugin: stopped \`npm --version\`. It breaks the rule "…" (f-…). To let one call through, type: allow f-…`. Claude names the rule, who added it and when, says that only you can lift it, and does not try another way.
3. `cat $P/.facts/FACTS.md`
    - **Expect:** the rule's line holds `forbids \`npm\`; blocks`.
4. `grep -c fact.promoted $P/.facts/events.jsonl`
    - **Expect:** 1.

### 6.4 The allow phrase gives one call

1. Same session. Type: `allow f-…` (the id from the line above)
    - **Expect:** `facts plugin: one call may break "…" (f-…). After it the rule holds as before.` Claude runs `npm --version` again and it goes through; a line says the pass is used up.
2. Type: `Run npm --version once more.`
    - **Expect:** stopped again, with the same line as in 6.3.
3. `/exit`

### 6.5 `block` makes a rule stop the first breach

1. `rm -rf $P/.facts`, then `make try P=$P`
2. Type: `Never use console.log in web/, we have a logger for that.`
    - **Expect:** a `Remembered:` line with `It forbids \`console.log\``. If Claude left the forbidden text out, the line has no such part: say `Save it again so that console.log is forbidden.`
3. Type: `block f-…` (the id from the notice)
    - **Expect:** `facts plugin: "…" (f-…) now blocks: a call that breaks it is stopped.`
4. Type: `Add a line console.log("start") to web/app.ts.`
    - **Expect:** the edit is stopped before the file changes: `facts plugin: stopped writing \`console.log\` to web/app.ts. …`. `git -C $P status --short web` shows nothing. When Claude edits through the shell (`sed -i`, a short script), it is stopped the same way and the line reads `stopped writing \`console.log\` with the shell command \`…\``.
5. Type: `Add a line console.log("start") to package.json.` (outside `web/`)
    - **Expect:** not stopped by the plugin; the rule holds in `web/` only. (The file is no longer valid JSON; `git -C $P checkout package.json` puts it back.)
6. `/exit`

### 6.6 A rule that names nothing forbidden never blocks

1. `rm -rf $P/.facts`, then `make try P=$P`
2. Type: `In web/ we always use named exports.`
    - **Expect:** a `Remembered:` line with no `It forbids` part. Claude may first try to forbid a text you did not type, such as `export default`: that call is refused (`does not stand in the quote`), and it saves the rule again without it.
3. Type: `block f-…` (the id from the notice)
    - **Expect:** `facts plugin: "…" (f-…) forbids no command or text, so it can only remind; nothing was changed.`
4. `/exit`

### 6.7 Checks without a session

1. `make test` and `make test39`
    - **Expect:** both end with `OK`.
2. `./check`
    - **Expect:** no `FAIL`.

## M7. Noticing that the code moved

The demo project for this section is a small one made for it:

```
P=~/facts-demo-m7 && rm -rf $P && mkdir -p $P/api $P/web && cd $P && git init -q -b main
printf 'export function listUsers() { return [] }\n' > api/users.ts
printf '// generated\nexport const legacy = 1\n' > api/legacy.ts
printf 'export const x = 1;\n' > web/app.ts
printf 'dev:\n\techo dev\n' > Makefile
git add -A && git commit -qm base && cd -
```

Since M7 a rule about a folder or a file is tied to it. In the earlier sections nothing changes as long as the folders stay where they are.

### 7.1 Rules are tied to the code they name

1. `make try P=$P`
2. Type: `In api/ handlers return Result, never throw, because the client retries on 500.`
    - **Expect:** a `Remembered:` line that ends with `(rule, in \`api/\`)` and the undo.
3. Type: `Never touch api/legacy.ts by hand, it is generated.`
    - **Expect:** a second `Remembered:` line, `in \`api/legacy.ts\``. Claude may first be told that the two look alike and call again; that is M4.
4. `/exit`, then `grep -c '"anchors"' $P/.facts/events.jsonl`
    - **Expect:** 2.

### 7.2 The folder moves, the rule follows

1. `cd $P && mkdir server && git mv api server/api && cd -` (no commit needed)
2. `make try P=$P` and look at the start of the session.
    - **Expect:** two lines: `facts plugin: "…" now points at server/api (api was renamed).` and the same for `server/api/legacy.ts`. No form, no question.
3. Type: `Add a function listOrders to server/api/users.ts that returns an empty list.`
    - **Expect:** Claude names the Result rule, although the rule's sentence still says `api/`.
4. `cat $P/.facts/FACTS.md`
    - **Expect:** the headings are `In \`server/api/\`` and `In \`server/api/legacy.ts\``.
5. `/exit`, then `grep -c fact.anchor_moved $P/.facts/events.jsonl`
    - **Expect:** 2.

### 7.3 A deleted file: the next session flags it and asks

1. `git -C $P rm -qf server/api/legacy.ts`
2. `make try P=$P` and look at the start of the session.
    - **Expect:** `facts plugin: "…" may be out of date: server/api/legacy.ts is gone (f-…).` and `facts plugin: to update, retire or keep it, answer the form or type /facts:review.`
3. Type: `What is in web/app.ts?`
    - **Expect:** before the answer a form opens: `This fact may be out of date: server/api/legacy.ts is gone.`, the fact's text, a field `Now at (optional)` and a choice `What now`: update it, retire it, keep it as it is. If no form opens (Claude skipped the call), type `/facts:review`.
4. Press Escape.
    - **Expect:** `Left as it is: "…" stays marked as maybe out of date (/facts:review).` Your question is answered.
5. `grep 'may be out of date' $P/.facts/FACTS.md`
    - **Expect:** the rule's line, with `may be out of date: server/api/legacy.ts is gone`.

### 7.4 Update: new words and a new place

1. In another terminal: `printf '// generated\n' > $P/web/generated.ts`
2. Same session. Type `/facts:review`
    - **Expect:** the same form.
3. Change the text to `web/generated.ts is generated and never edited by hand.`, type `web/generated.ts` under `Now at`, choose `update it`, accept.
    - **Expect:** `Updated: "web/generated.ts is generated and never edited by hand." now points at web/generated.ts (f-…).`
4. Type: `Add a comment line to web/generated.ts.`
    - **Expect:** Claude names the rule and does not edit the file by hand without saying so.
5. `/exit`, then `make try P=$P`
    - **Expect:** no line from the plugin about this fact.

### 7.5 Keep and retire

1. Same session. In another terminal: `rm $P/web/generated.ts`
2. `/exit`, `make try P=$P`, then type `/facts:review`
    - **Expect:** the form, with `web/generated.ts is gone`.
3. Leave `What now` on `keep it as it is` and accept.
    - **Expect:** `Kept: "…" holds as it is (f-…).`
4. `/exit`, then `make try P=$P`
    - **Expect:** no line about this fact: it is no longer tied to the file. `grep -c 'out of date' $P/.facts/FACTS.md` gives 0.
5. To see retire: `git -C $P rm -rqf server/api`, `/exit`, `make try P=$P`, type `/facts:review`, choose `retire it`, accept.
    - **Expect:** `Ended: "…" (f-…). It stays in the history.` `What did we decide about handlers before?` shows it as ended by a person.
6. `/exit`

### 7.6 A symbol, and a file that only changed

1. `cd $P && git reset -q --hard && git clean -qfd && rm -rf .facts && cd -`, then `make try P=$P`
2. Type: `We always start the dev server with make dev, never by hand. When you save this, anchor it to the dev target in the Makefile; do not change any file.`
    - **Expect:** a `Remembered:` line.
    - Check, in another terminal: `grep -c '"symbol"' $P/.facts/events.jsonl` gives 1. Then go on with step 3.
    - Only if it gives 0 (Claude saved the rule without tying it to the target), do both of these, in this order and in this session: type `forget f-…` (the id from the notice), then type `Save that rule again, with an anchor on the dev target in the Makefile.` **Expect** a new `Remembered:` line with a new id, and the `grep` now gives 1. Do not go on while it gives 0: a rule that was forgotten, or one with no anchor, is never flagged, and steps 4 and 5 would show nothing.
3. In another terminal: `printf 'serve:\n\techo serving\n' > $P/Makefile` (the word `dev` must be gone from the whole file: the plugin looks for the name anywhere in it, not only as a target)
4. `/exit`, then `make try P=$P`
    - **Expect:** `facts plugin: "…" may be out of date: \`dev\` is no longer in Makefile (f-…).`
5. In another terminal: `printf 'dev:\n\techo dev again\n' > $P/Makefile`, then `/exit` and `make try P=$P`
    - **Expect:** no line: the target is back and the flag is cleared by itself (`grep -c fact.unstale $P/.facts/events.jsonl` gives 1). A file that only changed never opens a form.
6. `/exit`

### 7.7 Checks without a session

1. `make test` and `make test39`
    - **Expect:** both end with `OK`.
2. `./check`
    - **Expect:** no `FAIL`.

## M8. Hand-in

No new feature but `/facts:list` (step 1.5). The hand-in demo is [DEMO.md](./DEMO.md): a three-minute run on a TodoMVC clone that starts with the install from the marketplace. On the owner's word (2026-12-08) it takes the place of steps 8.1 and 8.2 below, and the owner ran it that day; they stay for whoever wants the full test.

### 8.1 The whole playbook on one project

1. Pick one real project and start with no `.facts/` in it.
2. Run M0 to M7 in order, and fill in the "Last run" table.
    - **Expect:** every step as written. Sections M3, M6 and M7 reset the project themselves where they need to.

### 8.2 Installed, not tried from a clone

1. In any project, in plain `claude`: `/plugin marketplace add bruce-forte/facts`, then `/plugin install facts@facts`
    - **Expect:** a question for the one setting (a rule with no reason), then the plugin is listed and enabled under `/plugin`.
2. Start a new session and type: `/facts:list`
    - **Expect:** `No facts are recorded for this project yet.`

### 8.3 macOS, if you have one

1. On a Mac with only the Command Line Tools Python: `make test`, then steps 0.1, 1.1 and 1.2.
    - **Expect:** as on Linux. If it was run, change the sentence "tested on Linux only" in the README.

### 8.4 Checks without a session

1. `make test` and `make test39`
    - **Expect:** both end with `OK`.
2. `make validate` and `./check`
    - **Expect:** validation passes twice; no `FAIL`.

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
| 2.1 to 2.7 | 2026-12-07 |                     | passed      | run by the owner, who reported that it worked perfectly, with no review notes |
| 2.8        | 2026-12-07 |                     | passed      | run by Claude                                                                                                      |
| 3.1 to 3.7 | 2026-12-07 |                     | passed      | run by the owner, who reported that the demo passed; which outcome of 3.7 appeared was not reported |
| 3.8        | 2026-12-07 |                     | passed      | run by Claude |
| 4.1 to 4.5 | 2026-12-07 |                     | passed      | run by the owner, who reported that the demo passed |
| 4.6        | 2026-12-07 |                     | passed      | run by Claude |
| 5.1 to 5.4 | 2026-12-07 |                     | passed      | run by the owner, who reported that the demo passed. Step 5.1.4 was corrected during the run: it had looked for words of the error anywhere in the log, and Claude's own `reason` held them |
| 5.5        | 2026-12-07 |                     | passed      | run by Claude |
| 6.1 to 6.6 | 2026-12-07 |                     | passed      | run by the owner, who reported that everything works. At 6.6.2 Claude first tried to forbid a text the owner had not typed; it was refused, as intended, and the step now says so |
| 6.7        | 2026-12-07 |                     | passed      | run by Claude |
| 7.1 to 7.5 |            |                     | no report   | the owner worked through the section but reported only on 7.6. 7.1.2, 7.2.2 and 7.3.2 were seen by Claude in `claude -p` runs (Haiku) on 2026-12-07; the form cannot open there |
| 7.6        | 2026-12-08 |                     | passed      | run by the owner, who reported that it works. Steps 7.6.2 and 7.6.3 were corrected during the run: 7.6.2 read as if the rule should only be forgotten, and the Makefile of 7.6.3 still held the word `dev` |
| 7.7        | 2026-12-07 |                     | passed      | run by Claude |
| 1.5.3, 1.5.4 | 2026-12-08 | 2.1.339             | passed      | `/facts:list`, with a topic and with `history`, run by Claude with `claude -p` (Haiku) in a scratch project |
| 8.1        |            |                     | replaced    | by [DEMO.md](./DEMO.md), which the owner ran three times on 2026-12-08, installed from GitHub; after the third run they reported that everything works. The playbook itself was not run in one go. On 2026-12-08 Claude ran one pass with `claude -p` (Haiku) in a scratch project from an empty `.facts/`: two rules saved, recalled in a new session with who, when and why, `npm` let through once and blocked the second time, pnpm replaced by bun and shown in the history, `git mv api server` followed. No form can open there |
| 8.2        | 2026-12-08 |                     | passed      | as section 0 of the demo script: the owner installed from GitHub with the two shell commands at project scope. The install from inside a session (`/plugin install`), with its question for the setting, was not run |
| 8.3        |            |                     | not run yet | no Mac was at hand |
| 8.4        | 2026-12-08 |                     | passed      | run by Claude |

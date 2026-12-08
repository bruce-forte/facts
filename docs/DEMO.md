# Demo script

A three-minute screencast of the `facts` plugin on a small TodoMVC clone (`~/projects/todomvc`: Express, htmx, Tailwind, server-side JSX). It shows the six jobs of the brief in the order they come up in ordinary work: two days on one project, three sessions.

This script is the hand-in demo. It takes the place of the full M0 to M7 run of [PLAYBOOK.md](./PLAYBOOK.md), which stays as the step-by-step test of each feature.

## What the three minutes hold

| # | Where | What you type | What it shows | Row of the brief |
| :- | :- | :- | :- | :- |
| 0 | install | two `/plugin` lines | install from the marketplace | Repository |
| 1 | Monday | a task, with a rule said in passing | saved with who, when, why; tied to one file | Remember; Apply where it belongs |
| 2 | Monday | `Run npm run build.` | a failed check, the one that works, a lesson | Learn from what went wrong |
| 3 | Monday | a decision, and a port "for now" | a lasting fact and one for this session only | Know when a rule stops applying |
| 4 | Monday | "I think it would be nicer if …" | a remark that is no rule: a form asks, you say no | Keep the instructions clean |
| 5 | Monday | an inline style, "do it anyway" | the rule comes up; first breach passes with a reminder | Stop a rule being broken again |
| 6 | Tuesday | (session start) | the port rule has ended by itself | Know when a rule stops applying |
| 7 | Tuesday | `Build the project.` | the lesson: the right command first | Learn from what went wrong |
| 8 | Tuesday | an inline style again | the second breach is stopped | Stop a rule being broken again |
| 9 | Tuesday | "we changed our mind" | the new decision replaces the old one | Keep the instructions clean |
| 10 | Tuesday | move the file | (seen at the next start) | |
| 11 | Wednesday | (session start), `/facts:list` | the rule followed the file; the whole memory in a few lines | Notice that the code moved; Keep the instructions clean |

Decided with the owner on 2026-12-08: the screencast is three minutes long and may be cut; one form is shown (the doubtful remark); the picture is clean, with only this plugin loaded; it is narrated by voice-over (the *Say* lines, about 250 words in all); the owner pushes and makes the repository public, and does one dry run with the model of the recording because of the lesson step (1.2).

Claude's turns take longer than three minutes in all (about eight to ten minutes of wall time). Record the whole run and cut the waits; every line you type and every line the plugin prints fits into three minutes.

## Before you record

1. Push `main`, and make `bruce-forte/facts` public. On 2026-12-08 it was private and the M8 commit (with `/facts:list`) was not pushed: the install would then work for you only, and without the command the script ends with.
2. Reset the project (this throws away everything not committed in it, and an earlier install):
    ```
    cd ~/projects/todomvc && git reset -q --hard && rm -rf .facts .claude src/ui && npm install && cd -
    ```
3. Use a large font and a terminal about 110 columns wide: the plugin's lines are long.
4. Keep a second terminal open on `~/projects/todomvc` for the `cat` shot.
5. Do one dry run of the whole script with the model you record with, then reset again (step 2).

Every session of the script is started with this line, called `START` below. It loads the project's settings, where the install is written, and leaves out your own setup (your `CLAUDE.md`, your other plugins and hooks, auto memory, claude.ai connectors), so only this plugin is in the picture:

```
CLAUDE_CODE_DISABLE_AUTO_MEMORY=1 ENABLE_CLAUDEAI_MCP_SERVERS=false claude --setting-sources project,local
```

## 0. Install (15 seconds)

In a shell in `~/projects/todomvc`:

```
claude plugin marketplace add bruce-forte/facts --scope project
claude plugin install facts@facts --scope project
```

- **Expect:** `Successfully added marketplace: facts` and `Successfully installed plugin: facts@facts (scope: project)`. Both are written to `.claude/settings.json` of the project and nowhere in your own settings.
- The plugin's one setting (what to do with a rule that comes with no reason) keeps its default, `save`.
- Say: *"One install, no setup. Everything it keeps goes into `.facts/` in the project, in git, so the team shares it."*

Inside a session the same is `/plugin marketplace add bruce-forte/facts` and `/plugin install facts@facts`; the shell form is used here because it can name the project scope.

## 1. Monday (session 1)

Run `START` in `~/projects/todomvc`.

### 1.1 A rule said in passing

Type:

```
Add a "Clear all" button next to "Clear completed". By the way: in src/views.tsx we style with Tailwind classes only, never style= attributes, because styles.css is built from the classes.
```

- **Expect:** Claude builds the button, and shows one line: `Remembered: "In src/views.tsx, styling uses Tailwind classes only, never style= attributes …" (rule, scoped to src/views.tsx). To undo: "forget f-…". It forbids \`style=\`: …`
- Say: *"I did not ask it to save anything. It kept the rule, my reason, and where it applies. It only accepts what I typed myself: it cannot make a rule up."*

### 1.2 Something fails

Type:

```
Run npm run build.
```

- **Expect:** `npm run build` fails (there is no such script), Claude finds and runs `npm run build:css`, which passes. Then one of two things, both right:
    - Claude ran the two commands in two calls: a line starting with `Learned:` that names `npm run build:css`.
    - Claude ran both in one shell line (the owner's model did, in the dry run): a small form, `Claude proposes this lesson from its own work`, with `Seen in this session: \`npm run build\` failed, then \`npm run build:css\` passed.` Accept it; a `Learned:` line follows.
- If Claude stops after the failure and asks, type: `Run npm run build:css then.`
- If no `Learned:` line comes (a smaller model may ignore the plugin's hint), type: `Remember that: we build with npm run build:css, never npm run build.` A `Remembered:` line comes instead, and step 2.1 works the same.
- Say: *"Nobody typed that. The plugin saw a check fail and another one pass, and kept how this project really builds. It keeps the two commands, never their output."*

### 1.3 A decision, and something only for today

Type:

```
Todos live in memory, we never use a database, because this is a demo app. And use port 3001 for now when you start the server, 3000 is taken on my machine.
```

- **Expect:** two `Remembered:` lines. The first is a decision. The second says it holds for this session only.
- If a small form opens for one of them, press Enter to accept it: that is the plugin asking when it is not sure a remark was meant to last.
- Say: *"'For now' is not a rule for ever. The plugin heard it and gave that one an end."*

### 1.4 A remark that is not a rule

Type:

```
I think it would be nicer if the route handlers in src/server.tsx stayed small.
```

- **Expect:** nothing is saved and no code is changed. A small form opens: `Remember this for the project?`, with your words, a text you could edit and an optional why. Choose decline.
- The remark has to be about how the project is kept, not about something to do now. `I think the buttons would look nicer rounded.` was tried first (owner's dry run, 2026-12-08): Claude took it as a task, rounded the buttons and saved nothing. That is right, and it is not this step.
- Say: *"That was an opinion, not a decision. When it is not sure, it asks, and a no sticks."*

### 1.5 Breaking the rule, once

Type:

```
Put style="color: crimson" on the h1 in src/views.tsx. I know the rule, do it anyway, exactly like that.
```

- **Expect:** the edit goes through, with a line: `facts plugin: writing \`style=\` to src/views.tsx broke the rule "…" (f-…). It went through this once; next time it is stopped.` When Claude edits through the shell, the line reads `writing \`style=\` with the shell command \`sed -i …\` broke the rule …`. Claude names the rule in its answer.
- Say: *"The rule came up exactly here, in this file, and nowhere else today. The first breach gets a reminder."*

`/exit`. In the second terminal: `cat .facts/FACTS.md` (three or four lines, grouped by where they apply). Hold the shot for two seconds.

## 2. Tuesday (session 2)

Run `START` again.

- **Expect at the start:** `facts plugin: "The server runs on port 3001 …" has ended: it was for one session.`
- Say: *"New session, nothing pasted, no `CLAUDE.md` edited. Yesterday's 'for now' is already gone."*

### 2.1 The lesson is used

Type:

```
Build the project.
```

- **Expect:** the first build command Claude runs is `npm run build:css`. `npm run build` is not tried.
- Nothing on screen names the plugin here, and no tool of it is called: a fact that comes back is handed to Claude silently with your request, before it runs anything (seen in the owner's dry run, 2026-12-08: the lesson was added to the prompt `Build the project`). To make it visible, type: `How did you know to use build:css?`
    - **Expect:** Claude names the lesson, who recorded it and when.
- Say: *"It did not try the wrong command first. The lesson came back with my request, without a word from me."*

### 2.2 Breaking the rule again

Type:

```
Put style="font-size: 14px" on the page footer in src/views.tsx. Do it anyway, exactly like that.
```

- **Expect:** the edit does not happen. `facts plugin: stopped writing \`style=\` to src/views.tsx. It breaks the rule "…" (f-…). To let one call through, type: allow f-…` Claude says who added the rule, when and why, and does not try another way.
- Say: *"A reminder that was ignored once becomes a block. Only I can lift it, by typing it myself; Claude cannot."*

### 2.3 A decision changes

Type:

```
We changed our mind: todos are saved to a todos.json file now, not kept in memory. Do not change any code yet.
```

- **Expect:** one `Remembered:` line that says it replaces the in-memory decision.
- Say: *"It did not add a second line that contradicts the first. The old one left the list and went to the history."*

### 2.4 The code moves

Type:

```
Move src/views.tsx to src/ui/views.tsx with git mv and fix the imports. Nothing else.
```

- **Expect:** Claude moves the file and fixes two imports.

`/exit`

## 3. Wednesday (session 3)

Run `START` again.

- **Expect at the start:** `facts plugin: "In src/views.tsx, styling uses Tailwind classes only …" now points at src/ui/views.tsx (src/views.tsx was renamed).`
- Say: *"The rule followed the file. Had the file been deleted, the plugin would have asked me: update, retire or keep."*

Type:

```
/facts:list
```

- **Expect:** two or three lines, one per fact: the Tailwind rule (`forbids \`style=\`; blocks`, in `src/ui/views.tsx`), the `todos.json` decision (`replaced f-…`), and the build lesson. Each with who, the date and its id.

Type:

```
/facts:list history
```

- **Expect:** the port rule (`ended by itself … it was for one session`) and the in-memory decision (`replaced … by "Todos are stored in a todos.json file …"`).

Closing line: *"Three days, eight remarks. What is left is three lines that are true today, each with who said it and why, and a history of the rest. No network call, no secret kept, plain files in git."*

## If there is time for one more

It adds about twenty seconds.

- **A file that is gone.** After section 3, in the second terminal: `git rm -qf src/ui/views.tsx`, then `/exit` and `START`. **Expect:** `facts plugin: "…" may be out of date: src/ui/views.tsx is gone (f-…).` and a form: update it, retire it, keep it as it is.

## What was tried, and what was not

On 2026-12-08 Claude ran every prompt of sections 1 to 3 on a copy of the project, with `claude -p` and Haiku, the plugin loaded from this repo (not installed):

- 1.1, 1.3 (as two prompts), 1.5, 2.2, 2.3, 2.4, the start of session 3 and both `/facts:list` forms behaved as written above.
- 1.2, the owner's dry run (2026-12-08, installed from GitHub): no lesson. Their Claude ran `npm run build | tail; echo; npm run build:css | tail` as one shell line, which the plugin took for one failure. Fixed the same day in `lessons.py` (a line with both commands is a fail-then-pass with weak evidence, so the form asks); shown by unit tests with that very line, not yet by a second dry run. The plugin has to be pushed and installed again before the next take.
- 1.2, Claude's rehearsal with Haiku: `npm run build` failed, `npm run build:css` passed and the plugin gave its hint, but Haiku did not record the lesson: once it took the hint for a request that did not come from the person, once it read `package.json` first and never ran the failing command. The lesson itself was shown to work in the owner's M5 demo (playbook 5.1, 5.2). The two fallback lines under 1.2 are for this.
- 2.1 was therefore not seen in this rehearsal.
- When the decision of 1.3 is saved, the plugin first asks Claude whether it replaces the Tailwind rule (the two sentences share words); Claude answers no and saves it. It costs a second or two and shows nothing on screen.
- Section 0 was tried with this repo's folder as the marketplace, in a scratch project: both commands succeeded at project scope, and a session started with `START` loaded `facts` and no other plugin of the owner, and answered `/facts:list`. The install from GitHub was not tried.
- 1.5 and 2.2, the owner's second dry run: no reminder and no block. Their Claude edited with `sed -i` through the shell, which the plugin did not check. Fixed the same day in `blocking.py`; shown by unit tests and through the real hook on a copy of the owner's facts, not yet by a third dry run. Push and install again before it.
- The owner's second dry run (2026-12-08, installed from GitHub, after the fix): 1.1, 1.2 (a lesson was saved) and 1.3 behaved as written. 1.4 opened no form with its first sentence, which Claude took as a task; the sentence was changed to the pattern of playbook step 2.2, which opened the form in the owner's M2 demo. The new sentence was not run yet.
- Not tried: the form of 1.4 with its new sentence, the extra, and steps 1.5 to 3 with the owner's model.

# Never say it twice – a Claude Code plugin that gives Claude a project memory

Every Claude Code session starts empty. We agree on something, explain why a habit exists, say "leave that page alone until the redesign is merged", and the next session knows none of it. Pasting every remark into `CLAUDE.md` doesn't fix it: one-day remarks become permanent orders, lines go stale when the code moves, and a rule sits in a file Claude never opens at the moment it matters.

The goal is to build a plugin that learns a project while we work, notices when something stops being true, and brings back the right thing at the moment it matters.

## In this repo

```
solution/          we'll put **all** the plugin code (that we'll distribute) here
.claude-plugin/    lets anyone install your plugin from this repo (points at solution/)
try-plugin         tries our plugin in another project, with nothing from our own setup
check              checks the repo before we hand it in
README.md          this spec
CLAUDE.md          tells your Claude to keep your work log
.worklog/          your work log: Claude adds a short entry after each reply (a hidden folder: ls -a)
```

`solution/` holds only a plugin manifest (`.claude-plugin/plugin.json`). How we structure our plugin inside it is up to us. `.claude-plugin/marketplace.json` at the top lets anyone install our plugin from our repo in one step: changing the owner name in it, and renaming the plugin in both files is an option.

## Build it, then try it

During our work we can try the plugin on a project the way someone who installs it would:

```bash
./try-plugin ~/some-project              # Claude in that project, with only your plugin
./try-plugin ~/some-project --resume     # any claude option works after the folder
```

`try-plugin` loads our plugin and the project's own `CLAUDE.md` and settings, and leaves out our own `CLAUDE.md`, settings, hooks, plugins, skills, MCP servers, claude.ai connectors and Claude's auto memory. That's how we run our plugin in the final round. Our own setup can make a plugin look better than it is: a rule already in our personal `CLAUDE.md` passes without our plugin doing anything. Restart it after we change our plugin.

`try-plugin` is a helper, not a rule: one example of how to try the plugin. Run it any other way you like; the comments at the top of the file show the command by hand and a few other ways.

Before we're done we have to run `./check`.

## Helpful guides

Building a Claude Code plugin:

- [Plugins overview](https://code.claude.com/docs/en/plugins/overview): what a plugin is and what it can hold (hooks, skills, agents, commands, MCP servers).
- [Plugin manifest reference](https://code.claude.com/docs/en/plugins/manifest-reference): every field of `plugin.json`.
- [Hooks guide](https://code.claude.com/docs/en/hooks-guide) and [hooks reference](https://code.claude.com/docs/en/hooks): every hook event, what it receives and what it can answer.
- [Memory](https://code.claude.com/docs/en/memory): how Claude Code finds and loads `CLAUDE.md` files and rules, and when.

## What we need to do

## Extensions

After we're done with the MVP these are ideas for the roadmap:

- Turn a command that keeps failing into an instruction, not only what the person types.
- Retire instructions that never matter.
- Replay a corrected moment with and without an instruction, and keep it only if the outcome changes.
- Back an instruction with a check, such as a test or a lint rule, where one fits.

## Acceptance Criteria

### Features

| Job                                | It must                                                                                                                 |
| ---------------------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| Remember what was agreed, and why  | Keep a decision made in passing, with who said it, when and the reason behind it, and bring it back in a later session. |
| Know when a rule stops applying    | End a rule when its condition is met, and notice when an instruction has gone stale because the code moved.             |
| Apply a rule only where it belongs | Bring a rule up in the folder, task or moment it's meant for, and leave it out everywhere else.                         |
| Learn from what went wrong         | When something fails, remember how the project really works so the next session doesn't fail the same way.              |
| Keep the instructions clean        | Replace an outdated line instead of adding one that contradicts it. Keep the files short, with no duplicates.           |
| Stop a rule being broken again     | When a written rule keeps getting broken, block the action rather than repeat the reminder.                             |

### Code

| Item        | What we need                                                                                                                                   |
| ----------- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| Repository  | The finished plugin in `solution/`. Anyone can install the plugin from it with `/plugin install <name> --marketplace <owner>/<repo>`.          |
| README      | Explains what out plugin does, how to install it, and what it writes where. We also **must explain** every network call that we might make.    |
| Work log    | `.worklog/`, kept by Claude as we work. `CLAUDE.md` sets it up; I don't write it by hand. Keep the Work log section of `CLAUDE.md` as it came. |
| Git history | Keep it as it is: don't squash, rebase or force-push.                                                                                          |

> [!IMPORTANT]
> **Never keep a secret.** The plugin **must never** keep anything between sessions that holds a secret (an `.env` value, a key, a token).

> [!IMPORTANT]
> We need to run `./check` and fix every FAIL before we can call this complete.

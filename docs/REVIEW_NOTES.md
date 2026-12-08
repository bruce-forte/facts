# Review Notes

## M1

### Forget UX Problem

I'm seeing `To undo: "forget f-61c2e2fc"` when a fact is recorded. I think it would be better to have some sort of interactive menu where the user can manage their facts. Is this possible from within Claude Code, or alternatively can we create a small python TUI for this?

#### Resolution

### Paste Discrepancy

Until a certain threshold paste will show up in Claude Code as-is (as if I typed). Only after this threshold reached (in character length) will it show up as pasted code. You know this because it will start displaying something along the lines of "Pasted X lines" instead of the actual text. We also need to rework the `1.4.1` playbook example

#### Resolution

## M3

### Remember Until

When I type "We never merge until the checks are green." (Playbook 3.7.2) there are options for how long it should be remembered and I think "for good" is a bit ambiguous. Maybe "forever" or something similar would be better.

## M5 Lessons from failures

### Lesson is saved

The lesson gets saved but the last check in 5.1.4:

```
4. `grep -c "Missing script" $P/.facts/events.jsonl`
    - **Expect:** 0. The output of the failed command is nowhere in `.facts/`.
```

fails, grep returns `1`

## Misc

- I've noticed that there is no subcommand (eg: `/facts:list`) to list all the facts, or something similar. I can instruct the agent to list them, but it would be nice to have an "official" way to do this.
- I have to type in the `id` of the rule to allow forbidden calls once using `allow f-...`. This is bad UX, can we do better? Maybe a `/facts:allow` subcommand that gives us a list? Same stands for `block`
- Updating things that have been moved around is a chore. Manually typing rules and paths into a Claude form is bad UX. Can we do better?
- Staleness check should be using a small LLM (Haiku?) as opposed to symbol matching to reliably determine if a fact is outdated.
- There are a few checks that can be automated by using a subagent, for example the `ask` lifetime can be checked by Haiku using the description to figure out if it changed. There might be others, we need to check.
- Can we update the facts right when Claude moves the files around regardless of the way it was moved? It would be a hook that is fired on refactors.

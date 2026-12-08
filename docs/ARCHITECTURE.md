# Architecture of the `facts` plugin

How the plugin is put together and how its parts work with each other. This file is the map; the rules behind each part (what counts as a quote, when a fact is stale, what may block) are in [DESIGN.md](./DESIGN.md), and the reasons in [research/ideas-vs-requirements.md](./research/ideas-vs-requirements.md). What the plugin does for a person is in the [README](../README.md); a walk through all of it is in [DEMO.md](./DEMO.md).

The diagrams are Mermaid; GitHub draws them.

## In one paragraph

Claude Code talks to the plugin in two ways. **Hooks** fire on what happens in a session (it starts, the person types, a tool is about to run, a tool has run) and can add text to Claude's context or stop a tool call. An **MCP server** gives Claude four tools (`remember`, `list`, `forget`, `review`) and can open a form for the person. Both are the same Python package, started by one shell launcher, and both read and write one folder in the user's project, `.facts/`, through one module. A fact is never a row that gets edited: everything that happens to it is a line appended to a log, and the current facts are worked out from that log each time.

## Principles that shape it

- **One writer.** Every file the plugin writes goes through `store.py`, which checks the text for secrets and the event against the schema first. No other module opens a file for writing.
- **An append-only log.** `.facts/events.jsonl` is only ever added to; the current state is a fold over it that does not depend on line order. Two branches that both add facts merge by union with no conflict.
- **Code decides, Claude proposes.** Claude supplies the words of a fact and where it applies. Who, when, branch, source, tier and whether it blocks are set by plugin code. A quote is checked against what the person really typed.
- **No model call, no network.** Routing, matching, ranking and every check are plain code. The only model in the loop is the Claude of the session.
- **Fail open.** A missing `python3` or a crash in a hook exits 0 with one warning per session; the plugin never stops work through its own fault.
- **Only in `.facts/`.** Nothing is written to `CLAUDE.md`, `.claude/` or the plugin's own folder.

## Components

```mermaid
flowchart TB
    person(["Person"])

    subgraph cc["Claude Code session"]
        claude["Claude"]
        hookev["Hook events<br/>SessionStart, UserPromptSubmit,<br/>PreToolUse, PostToolUse,<br/>PostToolUseFailure, Stop, SessionEnd"]
        skills["Skills<br/>/facts:list, /facts:review"]
    end

    subgraph plugin["facts plugin (solution/)"]
        run["run.sh<br/>launcher: finds python3, always exits 0"]

        subgraph entry["Entry points"]
            dispatcher["dispatcher.py<br/>one program for every hook event"]
            server["server.py<br/>MCP server over stdio:<br/>remember, list, forget, review, the forms"]
        end

        subgraph logic["Rules of the plugin"]
            typed["typed.py<br/>what the person really typed"]
            gate["gate.py<br/>quote check, tier, duplicates, look-alikes"]
            strategies["strategies/<br/>RulesStrategy: admit, match, render, enforce"]
            recall["recall.py<br/>matching, ranking, budget, once per session"]
            lifetime["lifetime.py<br/>temporary words, conditions, the sweep"]
            lessons["lessons.py<br/>failed check, later pass, evidence, nudge"]
            blocking["blocking.py<br/>what breaks a rule, reminder, then deny"]
            anchors["anchors.py<br/>path and symbol, rename following, stale"]
            pending["pending.py<br/>remarks that wait, declined ones, form count"]
            render["render.py<br/>every line a person or Claude sees, FACTS.md"]
            settings["settings.py<br/>the plugin's one option"]
        end

        subgraph write["The one writer"]
            store["store.py<br/>append an event, fold the log, local files"]
            secrets["secrets.py<br/>refuse text that holds a secret"]
            schema["events.schema.json<br/>checked by vendored fastjsonschema"]
        end
    end

    subgraph facts[".facts/ in the user's project"]
        log[("events.jsonl<br/>append-only log, in git")]
        md["FACTS.md<br/>generated list for people, in git"]
        local[("local/<br/>this checkout only, ignored by git:<br/>pending, declined, asked, errors,<br/>session/ID/ prompts, checks, passes")]
    end

    git[("local git<br/>read only: user name, branches, renames")]

    person -- "types" --> claude
    person -- "answers a form" --> server
    claude -- "tool calls" --> server
    skills -- "tell Claude to call" --> server
    hookev --> run
    cc -. "starts the server" .-> run
    run --> dispatcher
    run --> server
    dispatcher -- "context for Claude,<br/>a line for the person, or deny" --> cc

    dispatcher --> logic
    server --> logic
    logic --> store
    store --> secrets
    store --> schema
    store --> log
    store --> md
    store --> local
    lifetime -. "reads" .-> git
    anchors -. "reads" .-> git
```

### What each part is for

| Part | File | Job |
| :- | :- | :- |
| Launcher | `solution/run.sh` | Started with `sh` for every hook and for the MCP server. Finds `python3`, runs it with `-I -B` (nothing from the project is importable, no cache is written), exits 0 whatever happens, and warns once at session start when Python is missing. |
| Hook wiring | `solution/hooks/hooks.json` | Sends all seven events to the launcher. PostToolUse and PostToolUseFailure only for Bash and the edit tools. |
| Dispatcher | `facts/dispatcher.py` | Receives one hook event as JSON, decides by event, tool and path what to do, and answers with context for Claude, a line for the person, or a deny. |
| MCP server | `facts/server.py` | A standard-library stdio server. Holds the four tools, the guidance Claude reads (`instructions`), and the forms (MCP elicitation). Declared in `solution/.mcp.json`, always loaded. |
| Skills | `solution/skills/*/SKILL.md` | `/facts:list` and `/facts:review`: each tells Claude to call one tool and show the result as it is. |
| Typed text | `facts/typed.py` | Strips wrappers and pastes from a prompt, so that only what the person typed can back a quote or an `allow`. |
| Gate | `facts/gate.py` | Decides what becomes of a proposed fact: saved, asked about in a form, kept for later, or refused with a hint. |
| Strategies | `facts/strategies/` | One strategy per kind of fact, four operations. The MVP has `RulesStrategy` for decisions, rules and lessons; other kinds can be added without touching the dispatcher or the store. |
| Recall | `facts/recall.py` | Which facts fit a prompt or a tool call, in what order, how many, and which were already shown in this session. |
| Lifetime | `facts/lifetime.py` | How long a fact holds, and the sweep that ends facts whose condition is met. |
| Lessons | `facts/lessons.py` | Watches checks fail and pass in a session and turns a fail-then-pass into evidence for a lesson. |
| Blocking | `facts/blocking.py` | Finds the tool call that breaks what a rule forbids, counts it, and turns the second breach into a deny. Reads `allow` and `block` from what the person typed. |
| Anchors | `facts/anchors.py` | Ties a fact to a path or a name in a file, follows a git rename, and flags the fact when the code is gone. |
| Pending | `facts/pending.py` | The remarks that wait for a yes or no, the hashes of declined ones, the count of forms per session. |
| Render | `facts/render.py` | Makes every line that is shown, and `FACTS.md`. |
| Settings | `facts/settings.py` | Reads the plugin's `userConfig` option (`why`) from the hook environment. |
| Store | `facts/store.py` | The only writer: appends events, folds the log into facts, writes `FACTS.md` and the files under `local/`, runs local git commands. |
| Secret check | `facts/secrets.py` | Called by the store before any write; a hit refuses the write. |
| Schema | `facts/schema/events.schema.json` | The format of an event, the source of truth; checked by `solution/vendor/fastjsonschema`. |

### Two processes, one folder

The dispatcher is a new process for each hook event and keeps nothing in memory. The MCP server is one process for the whole run of Claude Code. They never talk to each other directly; what one has to tell the other goes through `.facts/local/session/<id>/`:

- UserPromptSubmit stores what the person typed; the server checks a quote against it.
- PreToolUse leaves a note for each call to a plugin tool, with the session id and the plugin's setting, because Claude Code tells the server neither.
- PostToolUse stores which checks failed and passed; the server reads that evidence when a lesson cites it.

Session data is deleted when the session ends, and again at the next start.

### What each hook event does

| Event | The dispatcher |
| :- | :- |
| SessionStart | clears old session data; runs the lifetime sweep and the anchor sweep; brings up the always-on facts; says what ended, moved or may be out of date, and how many remarks wait |
| UserPromptSubmit | stores the typed text; reads `allow f-…` and `block f-…`; adds a nudge to call `remember` on decision wording; brings up the facts that fit the prompt |
| PreToolUse | approves the plugin's own tools and leaves the call note; for other tools, looks for a breach (reminder or deny) and brings up the facts that fit the file or command |
| PostToolUse, PostToolUseFailure | notes which check failed or passed; on a fail-then-pass adds a nudge to record a lesson |
| Stop | once per turn, reminds Claude when strong decision wording got no `remember` call |
| SessionEnd | deletes the session's data; removes `.facts/` when nothing was ever saved in it |

## Data

```mermaid
flowchart LR
    ev["an event<br/>fact.added, fact.retired, fact.violated, ..."] --> sec{"holds a secret?"}
    sec -- "yes" --> no1["refused, nothing written"]
    sec -- "no" --> sch{"fits the schema?"}
    sch -- "no" --> no2["refused, nothing written"]
    sch -- "yes" --> log[("events.jsonl<br/>one more line")]
    log --> fold["fold: all lines, any order"]
    fold --> cur["current facts<br/>text, why, who, when, where it applies,<br/>lifetime, anchors, violations, stale"]
    cur --> md["FACTS.md"]
    cur --> use["recall, blocking, list, sweeps"]
```

An event carries its id, type, the fact it is about, time, session, author, branch and source (`user-quote`, `evidence`, `inferred`, `system`). The full list of event types and fields is in [DESIGN.md](./DESIGN.md), "Events".

## The life of a fact

```mermaid
stateDiagram-v2
    [*] --> Proposed: Claude calls remember
    Proposed --> Refused: quote not typed, secret, no scope, duplicate
    Proposed --> Pending: doubtful, and the form was left or could not open
    Proposed --> Active: clear rule, or the person accepted the form
    Pending --> Active: accepted in the review
    Pending --> Declined: the person said no
    Refused --> [*]
    Declined --> [*]

    Active --> Blocking: second breach, or the person typed block
    Active --> Stale: its path or name is gone
    Stale --> Active: back again, kept or updated by the person

    Active --> Replaced: a newer fact supersedes it
    Replaced --> Active: the newer one is forgotten or runs out
    Active --> Expired: its lifetime is over (sweep)
    Active --> Retired: the person asked to forget it
    Stale --> Retired: retired in the form
    Blocking --> Retired: the person asked to forget it
    Expired --> [*]
    Retired --> [*]
```

Blocking and Stale are still current facts: a blocking rule is brought up and enforced, a stale one is brought up with a warning, and either can be replaced or run out like any other; a fact can be both at once. Only a fact that forbids something (a command, or a text in a file) can move to Blocking. A lesson never does. Nothing is deleted: a fact that ended stays in the log and shows in `/facts:list history`.

## Workflows

Each diagram shows one workflow from the person's words to the files. "Hooks" is the dispatcher, "Server" the MCP server, "Store" the writer with `.facts/` behind it.

### 1. Remembering what was said

```mermaid
sequenceDiagram
    actor P as Person
    participant C as Claude
    participant H as Hooks
    participant S as Server
    participant St as Store

    P->>C: "in api/ we never throw, because the client retries"
    C->>H: UserPromptSubmit
    H->>St: keep the typed text (local, this session)
    H-->>C: nudge: this sounds like a decision, call remember
    C->>H: PreToolUse (remember)
    H->>St: note for this call: session id, setting
    H-->>C: allow
    C->>S: remember(text, quote, reason, matchers)
    S->>St: read typed text, current facts
    Note over S: gate: was the quote typed? a secret?<br/>one sentence? a scope? a look-alike?
    alt clear rule
        S->>St: append fact.added
        S-->>C: Remembered ... To undo: forget f-...
    else doubtful remark
        S->>P: form: your words, the text, why, how long
        alt accepted
            P-->>S: accept, maybe edited
            S->>St: append fact.added (pending), fact.confirmed
        else declined
            P-->>S: decline
            S->>St: keep a hash of it (local), never offered again
        else left open
            S->>St: keep it for /facts:review (local)
        end
    else not typed by the person, or a look-alike
        S-->>C: refused, with a hint (or: say which fact it replaces)
    end
    C-->>P: shows the one line
```

A replacement is the same path with `supersedes`: the new fact is appended and the fold takes the old one out of the current list.

### 2. Bringing a fact back where it applies

```mermaid
sequenceDiagram
    actor P as Person
    participant C as Claude
    participant H as Hooks
    participant St as Store

    Note over P,St: a later session
    C->>H: SessionStart
    H->>St: fold the log
    H-->>C: the always-on facts, one line each

    P->>C: "add a handler for /orders in api/"
    C->>H: UserPromptSubmit
    H->>St: current facts, what this session already saw
    Note over H: match paths, commands, keywords,<br/>rank, at most two, each fact once per session
    H-->>C: the api/ rule, with why, who and when

    C->>H: PreToolUse (Edit api/orders.ts)
    H-->>C: facts for this file not shown yet
    C-->>P: does the work the way the rule says
```

Recall is silent: no tool is called and the person sees no line. A fact whose anchor file changed carries a short note; one whose code is gone carries "may be out of date".

### 3. Ending a rule when its condition is met

```mermaid
sequenceDiagram
    actor P as Person
    participant C as Claude
    participant H as Hooks
    participant G as Local git
    participant St as Store

    P->>C: "leave pricing/ alone until the redesign branch is merged"
    Note over C,St: saved as in workflow 1, with lifetime until-branch-merged
    Note over P,St: next session start
    C->>H: SessionStart
    H->>St: current facts with a lifetime
    loop each such fact
        H->>G: is the date over? branch merged or gone? path or text gone?
        alt it is surely over
            H->>St: append fact.expired
        else the plugin cannot tell
            H-->>C: ask the person, once a day
        end
    end
    H-->>P: one line per fact that ended
    H-->>C: these facts no longer hold
```

"For now" with no stated end gives a fact for this session only; the same sweep ends it at the next start.

### 4. Learning from what went wrong

```mermaid
sequenceDiagram
    actor P as Person
    participant C as Claude
    participant H as Hooks
    participant S as Server
    participant St as Store

    P->>C: "run the build"
    C->>H: PostToolUse / PostToolUseFailure (npm run build)
    H->>St: note: check "build" failed (local, the command, never its output)
    C->>H: PostToolUse (npm run build:css)
    H->>St: note: check "build" passed
    Note over H: same check, another command, no edit in between:<br/>strong evidence. After an edit, or both in one<br/>shell line: weak evidence
    H-->>C: nudge: record a lesson, evidence v-...
    C->>S: remember(kind lesson, evidence)
    S->>St: read the evidence of this session
    alt strong evidence
        S->>St: append lesson.evidence, fact.added
        S-->>C: Learned ...
    else weak evidence
        S->>P: form: Claude proposes this lesson, here is what was seen
    end
    Note over P,St: next session
    P->>C: "build the project"
    H-->>C: the lesson, before any command runs
    C-->>P: runs npm run build:css first
```

### 5. From reminder to block

```mermaid
sequenceDiagram
    actor P as Person
    participant C as Claude
    participant H as Hooks
    participant St as Store

    Note over P,St: a rule forbids a command (npm) or a text in a file (style=)
    C->>H: PreToolUse (first call that breaks it)
    H->>St: append fact.violated
    H-->>C: reminder with the rule, why, who, the call goes through
    H-->>P: one line: it went through this once

    C->>H: PreToolUse (second breach, any session)
    H->>St: append fact.violated, fact.promoted
    H-->>C: deny: what was stopped, the rule, how to lift it
    H-->>P: one line with: allow f-...

    opt the person lifts it for one call
        P->>C: "allow f-1a2b3c4d"
        C->>H: UserPromptSubmit
        H->>St: append fact.allowed_once, keep one pass (local)
        C->>H: PreToolUse (the same call)
        H-->>C: goes through, the pass is used up
    end
```

A breach is a Bash command that starts with a forbidden command, or a forbidden text that Edit, Write or a writing shell command (`sed -i`, a script, `>`) would put into a file the rule covers. `allow` and `block` are read from what the person typed; Claude cannot issue either.

### 6. Noticing that the code moved

```mermaid
sequenceDiagram
    actor P as Person
    participant C as Claude
    participant H as Hooks
    participant G as Local git
    participant S as Server
    participant St as Store

    Note over P,St: a rule is anchored to api/ (its path, and optionally a name in a file)
    C->>H: SessionStart
    H->>St: current facts with anchors
    loop each anchor
        alt path and name are there
            Note over H: nothing to do
        else path gone, git shows one place it went
            H->>G: diff with rename detection, from the anchor's commit
            H->>St: append fact.anchor_moved
            H-->>P: "..." now points at server/api
        else gone, nowhere to follow
            H->>St: append fact.stale
            H-->>P: "..." may be out of date
            H-->>C: call review with stale: true
        end
    end
    C->>S: review(stale: true)
    S->>P: form: what is gone, update it, retire it, or keep it
    alt update
        S->>St: append fact.confirmed, fact.anchor_moved, fact.unstale
    else retire
        S->>St: append fact.retired
    else keep
        S->>St: append fact.unstale (dead anchor dropped)
    end
```

The same check runs on a fact just before it is shown, so a rename made in the middle of a session is followed at the next recall.

## Extension points

- **A new kind of fact** (long guidelines, domain checks): a new class in `facts/strategies/` with `admit`, `match`, `render` and `enforce`. The dispatcher and the store do not change.
- **A new event type**: add it to `events.schema.json` and to the fold in `store.py`; old logs stay valid.
- **A new tool**: add it to `server.py`. As long as its name starts with `mcp__plugin_facts_`, the PreToolUse hook approves it and tells the server which session it belongs to.
- **A new condition for a lifetime, a new mark of a failed check, a new program that only looks**: one table each, in `lifetime.py`, `lessons.py` and `blocking.py`.

## Limits of this design

- The plugin sees a session only through hooks. What a tool call really does is judged from its input (the command, the text to write), never from its effect.
- Every hook starts a Python process and folds the whole log. That is fast for hundreds of facts; a log of many thousands of events would need a cache.
- Git is read through local commands only, so a squash merge and a move made outside git are not seen.
- A subagent's remarks are never captured, and its failures are not watched.

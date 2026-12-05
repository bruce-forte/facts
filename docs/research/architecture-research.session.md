# Architecture research session

## User

id like to create a fact checker in claude code. in order to determine whether a fact check is necessary id like to ise a decision model. is it possible to do this from a hook, and if yes does claude code have a decision model like jev available?

## Claude

Yes on both counts. I'm reading "jev" as a small, fast judge model; tell me if you meant something else.

### Built-in option: prompt hooks

Alongside plain shell hooks, the official docs describe prompt-based and agent-based hooks, where a Claude model evaluates the condition for judgment calls that fixed rules can't capture. _(source: claude)_

A `"type": "prompt"` hook is a single-turn check: per third-party guides, Haiku gets a yes/no question and answers with an `ok: true/false` verdict. That is your decision model. _(source: github)_

A `"type": "agent"` hook goes further: a sub-agent with Read, Grep and Glob access can inspect real state before deciding. _(source: github)_

### Where to hook it for a fact checker

- **Stop:** the judge reads Claude's finished answer and decides whether it contains checkable claims. Returning `decision: "block"` with a reason on this event makes Claude keep working, so the reason can be "verify claims X and Y with web search". _(source: mlops)_
- **UserPromptSubmit:** classify the incoming prompt instead. This event lets you enrich the prompt through `additionalContext`, for example "this needs fact checking, cite sources". _(source: mlops)_

```json
{
    "hooks": {
        "Stop": [
            {
                "hooks": [
                    {
                        "type": "prompt",
                        "prompt": "Does the last response contain factual claims that need verification? $ARGUMENTS"
                    }
                ]
            }
        ]
    }
}
```

Two caveats:

- On Stop, check `stop_hook_active` so the hook doesn't loop forever.
- The Haiku default comes from community guides. As far as I know, prompt hooks also accept a `model` field to override it, but confirm that in the hooks reference.

If you want a non-Claude judge, a command or HTTP hook can call any model you like and return the same JSON decision.

---

## User

ok. i'd like to have a fact database (sqlite?) locally. can this haiku decision model interact with it through MCP to check facts?

## Claude

Not directly: the prompt hook is a single-turn call, so the judge can't call tools. The hooks reference frames it as one-shot evaluation that hands back a JSON decision, and tool or MCP access isn't mentioned anywhere for it. You can still get the judge and the database working together in three ways: _(source: claude)_

1. **`mcp_tool` hook (closest to what you asked).** Claude Code has a hook type that calls an MCP tool itself, with no model in between. You give it the server name, the tool, and an optional input whose strings can pull values from the hook's JSON via `${path}`. Whatever text the tool returns gets parsed just like a command hook's stdout, so your SQLite MCP server can return the block decision or the context itself. _(source: claude)_
2. **Command hook script.** A script queries SQLite directly (no MCP needed), then calls Haiku with the claim plus the matching rows and returns the verdict. This gives you the most control and is the easiest to test.
3. **Judge decides, main Claude checks.** Keep the prompt hook on Stop as the "is a check needed?" gate. When it blocks, the main session, which does have your SQLite MCP server, does the lookup and corrects itself.

Agent hooks are a possible fourth route, but they're flagged experimental, and the tools named for them are Read, Grep and Glob. I couldn't confirm they can reach MCP servers, and I only read the first third of the reference page. _(source: claude)_

I'd start with option 3 for the gate and add option 2 if you want checks that don't depend on the main model. SQLite is a good fit, and adding FTS5 or an embedding column lets claims match facts that are worded differently.

---

## User

can i build a dispatcher too? the idea is to have multiple strategies (best practices, architecture, facts) and whenever claude tries to do something, id like to check it first. the use case is to build a knowledge base that can be injected into the context at the right time so that things that the user told the agent to remember/use/follow are remembered and recalled at the right moment. what would be the appropriate architecture for this?

## Claude

Yes. Hooks give you the interception points, and the dispatcher is one program registered on several of them.

### Shape

```
hook event ──> dispatcher (one process)
                 1. route: event + tool + file path
                 2. retrieve: SQLite candidates per strategy
                 3. judge: Haiku, only if ambiguous
                 4. act: inject / block / pass
```

### Which events to register

- **UserPromptSubmit:** recall rules relevant to the request and inject them up front.
- **PreToolUse:** check the action Claude is about to take (edits, new files, bash).
- **Stop:** fact-check the finished answer.
- **SessionStart and PostCompact:** re-inject the always-on rules, since compaction drops them.

### Strategies as plugins

Each strategy implements the same three functions: `applies(event)`, `retrieve(event)`, `decide(candidates)`.

- **Best practices:** runs on PreToolUse for Edit/Write, matched by file glob or language.
- **Architecture:** runs on PreToolUse for new files, moves and dependency changes.
- **Facts:** runs on Stop and UserPromptSubmit.

### Knowledge base schema

One table of entries with: `kind` (practice, architecture, fact), `text`, `scope` (path globs, tool names), `severity` (hint or hard rule), `source`, plus an FTS5 index or embeddings. The `scope` column does most of the "right moment" work: a rule about Ktor routes only fires when the file path matches.

### Write path

Expose a `remember` tool on your MCP server so Claude stores an entry when told to remember or follow something. A UserPromptSubmit judge that spots "always/never/remember" phrasing is a useful backup.

### Design rules that matter

- **Keep the fast path free of model calls.** PreToolUse fires for every tool call in the agentic loop, whereas UserPromptSubmit and Stop fire once per turn, so route and retrieve deterministically and call Haiku only when candidates exist and relevance is unclear. _(source: claude)_
- **Run it as a local daemon.** HTTP hooks are a supported hook type, which avoids a process start and a database open on every call. _(source: claude)_
- **Inject by default, block rarely.** Hints go in as context; only hard rules deny the tool call with a reason.
- **Dedupe per session.** Track which entries were already injected by `session_id`, and reset after compaction.
- **Budget the injection.** Context strings max out at 10,000 characters each, with anything longer diverted to a file and previewed, so send the top three to five entries. _(source: claude)_

One thing to verify before you build: I believe PreToolUse accepts `additionalContext` for a non-blocking hint, but I only confirmed it for Stop, UserPromptSubmit and PostToolUse. If it doesn't, deny-with-reason still works there.

---

## User

_[pasted: draw.io JSON of the user's diagram (`"version": "32.8.1"`, page "Page-1"), not included here]_

I've drawn a quick diagram, does it make sense? If not how would you fix it?

## Claude

Mostly yes: the Prompt → Hook(s) → Dispatcher → three strategies → stores chain is sound. I'd make five fixes.

1. **Widen the trigger.** Only "Prompt" fires the hooks, but you want to check whenever Claude tries to do something. Rename that box "Events" and cover the prompt, tool calls and end of turn.
2. **Add the return path.** Every arrow points away from Claude, so nothing comes back. The result has to flow strategy → dispatcher → hook → Claude's context, as either an injection or a block.
3. **Add a write path.** Both MCP boxes only read, so nothing ever enters the Fact DB or Ontology DB. Claude needs a `remember` tool that writes to the store.
4. **Take MCP out of the strategy path.** The strategies run inside your own hook process, so they can query SQLite directly, which is faster and simpler. MCP is the interface for Claude, so it belongs on Claude's side as the read/write door to the same store.
5. **Share the decision model.** Routing in the dispatcher should be deterministic (event type, tool, file path). The judgment call is whether a retrieved entry is relevant, and that happens inside the strategies, so the model should be available to them too.

I'd also merge the stores. Guidelines is a bare box while the other two are databases behind separate MCP servers. One SQLite file with a `kind` column and one MCP server is less to run, and it lets all three strategies share scoping and dedupe.

### Fixed version

```
Events (prompt / tool call / stop)
   │ triggers
Hook(s) ◄──── inject / block ────┐
   │                             │
Dispatcher (rule-based routing) ─┘
   │ delegates
   ├─ Fact Check ───┐
   ├─ Guidelines ───┼─► Decision Model
   └─ Architecture ─┘   (if ambiguous)
          │ reads
     Knowledge Store (SQLite)
          ▲ reads / writes
     MCP server ◄── Claude ("remember")
```

---

## User

Can you produce the result in the same drawio json format that I've posted so that I can update my diagram?

## Claude

The updated diagram is in `dispatcher-diagram.json`, in the same schema you posted. I checked that it parses and that every edge and label points at an existing cell, but I haven't imported it into draw.io.

- **Kept IDs:** every box and arrow that survives has its original ID, so an update should map onto your existing cells.
- **Renamed:** Prompt is now "Events (prompt / tool call / stop)", Fact DB is "Knowledge Store (SQLite)", and the first MCP box is "MCP Server".
- **Removed:** Ontology DB, the Guidelines box, the second MCP box, and the Dispatcher → Decision Model arrow.
- **Added:** a Claude box, the return path (Dispatcher → Hook(s) → Claude), Claude → MCP Server → Knowledge Store for remembering, and arrows from each strategy to the store and to the Decision Model.

Your format carries no positions, so the new Claude box and the new arrows will probably need placing by hand.

_[attachment: Dispatcher diagram, `dispatcher-diagram.json`, not included]_

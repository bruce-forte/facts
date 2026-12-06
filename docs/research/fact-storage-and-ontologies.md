# Fact storage, staleness, expiry, ontologies, secrets, retrieval

Research date: 2026-12-05. Scope: the storage-side ideas in [IDEAS.md](../IDEAS.md), checked against the spec in [INSTRUCTIONS.md](../INSTRUCTIONS.md) and primary sources.
Every claim carries a URL or a "local:" note (a command run on the research machine, listed in [Local checks](#local-checks)). `UNVERIFIED` marks anything not confirmed in a primary source or locally.

## Bottom line

| Idea | Verdict | One-line reason |
| --- | --- | --- |
| SQLite as the fact store | Overkill (for MVP) | No runtime with SQLite is guaranteed on a user's machine; at tens to hundreds of facts a JSONL file read in full is as fast and is diffable. |
| `node:sqlite` specifically | Works with changes | Needs Node >= 22.13 without a flag, still "release candidate" only from 25.7; fine as an optional accelerator, risky as a hard requirement. |
| better-sqlite3 / native modules | Won't work | Claude Code's automatic plugin dependency install runs with `--ignore-scripts`; native modules "download but don't compile". |
| Append-only JSONL event log + derived Markdown | Works | Zero dependencies, git-friendly, gives history and supersession; matches the Datomic "accumulate-only" idea. |
| Full Datomic-style EAV datoms | Overkill | A `fact_events` log plus a "current" projection gives identity, history, supersession and provenance with one tenth of the machinery. |
| Event sourcing + CQRS (write log, read projections) | Works | Log is the write side; rendered Markdown / hook-injected text is the read side. |
| Projection into `.claude/rules/*.md` with `paths:` frontmatter | Works with changes | Claude Code already loads path-scoped rules on demand; covers folder scope for free, but not tool/command/task scope and not blocking. |
| Staleness via path/symbol/content-hash anchors | Works | Existence and hash checks are millisecond-cheap; do them at SessionStart, re-check a single fact when it is about to be injected. |
| Staleness via git history (`--follow`, `-S`, `-L`) | Works with changes | Good for explaining and auto-repairing a moved anchor; belongs in a sweep, not the per-tool-call path. Breaks on shallow clones and non-git projects. |
| Typed, deterministic expiry conditions | Works | `git merge-base --is-ancestor`, date, path exists/absent are local and exact. Squash merges defeat branch reachability. |
| Expiry via `gh pr view` | Works with changes | Exact for squash merges, but is a network call that the README must explain; make it opt-in. |
| Expiry via stored arbitrary command | Works with changes | Deterministic, but a remembered string that gets executed automatically is an injection path; restrict to a fixed set of check types. |
| OWL ontology + reasoner in a hook | Won't work (MVP), nowhere on the roadmap as stated | Reasoners need a JVM or pip installs; OWL semantics do not flag "two addresses" as a violation; nothing maps a code edit to assertions deterministically. |
| SHACL instead of OWL | Overkill | Right semantics for constraints, but still needs pip + an RDF extraction step that does not exist. |
| Deny rules on tool input (regex/glob) in `PreToolUse` | Works | Zero-dependency, deterministic, and is exactly the spec's "block the action". |
| ast-grep / semgrep rules, generated tests | Roadmap | Fits "back an instruction with a check"; both need an installed tool, so only when the project already has one. |
| Secret scanning with gitleaks / trufflehog / detect-secrets | Won't work as a dependency | Go binaries or pip packages; trufflehog verification makes live network calls. Their rule ideas are reusable. |
| Zero-dependency secret guard (`.env` value denylist + prefix regexes + entropy) | Works with changes | Catches the spec's named cases; known gaps listed in section 6. |
| FTS5 / BM25 retrieval | Overkill | Works where SQLite exists, but ranking statistics are weak on a corpus of ~100 one-line facts; glob + tool + keyword overlap is enough. |
| Embeddings retrieval | Won't work (MVP) | Needs a model download or a network call per query. |
| Model picks from a compact index of fact titles | Works | The whole corpus fits in context; this is what Claude Code's own `MEMORY.md` index does. |

## 1. Embedded SQLite without a build step

### What Claude Code guarantees on a user's machine

- Claude Code is a native binary. The npm package "installs the same native binary as the standalone installer" and "The installed `claude` binary does not itself invoke Node." Node.js 22+ is only required to run the npm installer. https://code.claude.com/docs/en/setup
- System requirements list an OS, RAM, network and a shell ("Bash, Zsh, PowerShell, or CMD"). ripgrep is "usually included". Git is "optional". No Node, Python, Bun, jq or sqlite3 is listed. https://code.claude.com/docs/en/setup
- On native Windows, Git for Windows is optional; without it hooks run in PowerShell. Command hooks run via "`sh -c` on macOS and Linux, Git Bash on Windows, or PowerShell when Git Bash isn't installed." https://code.claude.com/docs/en/hooks
- Local confirmation: `claude` 2.1.337 here is an ELF executable, not a Node script (local).
- The official plugin docs nevertheless assume Node in their examples: MCP servers are declared as `"command": "node"`, and for Windows exec-form hooks the hooks page recommends `"command": "node", "args": [...]`. https://code.claude.com/docs/en/plugins/components.md , https://code.claude.com/docs/en/hooks
- Conclusion: **no scripting runtime is guaranteed.** Node is the de-facto assumption of the plugin ecosystem, not a guarantee. Hook types `prompt` and `agent`, and skills, need no local runtime at all (they run in the model). https://code.claude.com/docs/en/hooks

### Plugin dependency install (decisive for native modules)

- When Claude Code copies a marketplace plugin into its cache it installs the plugin's `package.json` dependencies if a supported lockfile is present, using npm or Bun "from the user's PATH". https://code.claude.com/docs/en/plugins/loading.md
- It runs with `--ignore-scripts`: "dependencies that build native modules in those scripts download but don't compile during this install". 60-second timeout; registry packages only; cannot be turned off. https://code.claude.com/docs/en/plugins/loading.md
- If the install fails or is skipped "the plugin still loads, but the parts of it that need the missing packages may not work." https://code.claude.com/docs/en/plugins/loading.md
- The documented fallback is a `SessionStart` hook running `npm install` into `${CLAUDE_PLUGIN_DATA}`. That is a build/install step with a network call. https://code.claude.com/docs/en/plugins/components.md
- `./try-plugin` loads the plugin from a directory. A `--plugin-dir` plugin "loads in place", and the automatic dependency install is described only for plugins copied into the cache, so in the judging setup `node_modules` would have to be committed. https://code.claude.com/docs/en/plugins/loading.md (inference from that page, not stated in one sentence there)

### Options

| Option | Availability | FTS5 | Risk for a zero-build plugin |
| --- | --- | --- | --- |
| `node:sqlite` | Added v22.5.0 behind `--experimental-sqlite`; unflagged in v22.13.0 and v23.4.0 "but still experimental"; "release candidate" (stability 1.2) since v25.7.0. https://nodejs.org/api/sqlite.html | Yes: Node's bundled build defines `SQLITE_ENABLE_FTS5`. https://raw.githubusercontent.com/nodejs/node/main/deps/sqlite/sqlite.gyp . Local: FTS5 table + `bm25()` worked on v25.9.0, SQLite 3.54.1. | Node not guaranteed; absent on Node 18/20 (both EOL per https://nodejs.org/en/about/previous-releases). No warning printed on 25.9.0 (local). Whether Node 22/24 print an `ExperimentalWarning` on stderr: UNVERIFIED (not tested locally; docs say "still experimental"). |
| `bun:sqlite` | Built into Bun ("import from the built-in `bun:sqlite` module"). https://raw.githubusercontent.com/oven-sh/bun/main/docs/runtime/sqlite.mdx | Local: FTS5 works on Bun 1.4.4 / Linux (SQLite 3.53.4). On macOS Bun uses Apple's SQLite build (same source); FTS5 there UNVERIFIED. | Bun is far less commonly installed than Node. |
| Python `sqlite3` | "This is an optional module. If it is missing from your copy of CPython, look for documentation from your distributor". Uses whatever SQLite library Python was linked against. https://docs.python.org/3/library/sqlite3.html | Depends on that library. Local: FTS5 present in both linuxbrew Python 3.14.4 and `/usr/bin/python3` 3.14.8 (Arch). macOS system Python and Debian/Ubuntu: UNVERIFIED (no machine to test). | No Python on stock Windows; on macOS `python3` comes with Xcode Command Line Tools, not the base OS (UNVERIFIED, from memory). |
| `sqlite3` CLI | Present here (`/usr/bin/sqlite3` 3.54.0, local). Ships with macOS (UNVERIFIED). Not on stock Windows; not in minimal Linux images. | Build-dependent. | Shelling out from sh means quoting SQL by hand; injection-prone. |
| better-sqlite3 | "Prebuilt binaries are available for major platforms/architectures"; fetching them happens in an install script. https://github.com/WiseLibs/better-sqlite3 | Yes (UNVERIFIED) | Blocked by `--ignore-scripts` (see above). Won't work without a hook-driven install. |
| sql.js (WASM) | SQLite compiled to WebAssembly with emscripten; database is "a virtual database file stored in memory"; persist by `db.export()` to a typed array and write the file yourself. https://github.com/sql-js/sql.js | Default build: not stated on the project page, UNVERIFIED. | Pure JS + wasm so it survives `--ignore-scripts`, but whole-file rewrite on every change, no cross-process locking, and it still needs Node. |

### Is SQLite needed at this scale?

- Local measurement: a 421 KB JSONL file (2000 events folding to 300 current facts) is read, parsed, folded and filtered by a Node script in 59 ms wall time, against 52 ms for `node -e 0` on the same machine. Opening a SQLite file via `node:sqlite` and running a query also took 52 ms. Process startup dominates; the store does not matter (local).
- Claude Code's own auto memory is plain Markdown: an index `MEMORY.md` (first 200 lines or 25 KB loaded at session start) plus topic files read on demand. https://code.claude.com/docs/en/memory
- A binary SQLite file cannot be reviewed or merged in git; a JSONL file can. Appends from two branches conflict only at the file tail, and git's built-in `union` merge driver (set with a `.gitattributes` line) concatenates both sides. https://git-scm.com/docs/gitattributes (page not fetched in this session: UNVERIFIED citation, behaviour known from git docs)
- What SQLite would add: transactions across concurrent sessions, indexed queries, FTS5. None is needed for hundreds of rows. Concurrent appends can be handled with one `appendFileSync` per event (single small write) plus tolerant parsing of a torn last line.

### Recommendation

1. **Storage: append-only JSONL event log + derived Markdown.** No database.
2. **Runtime: one dependency-free Node script** (CommonJS, no `node_modules`, written to run on any Node >= 18) invoked from hooks as `node "${CLAUDE_PLUGIN_ROOT}/..."`. Node is the least-bad assumption because the official plugin examples make it.
3. **Degrade without Node:** the hook command should test for `node` and exit 0 silently if absent, and the Markdown projection (plus a skill) keeps recall working through Claude Code's native loading with no runtime. Blocking (`PreToolUse` deny) does need a runtime.
4. Keep the storage interface narrow (append event, list current facts) so `node:sqlite` can replace it later if the corpus grows.

Where the files live is an owner decision; see open questions. `${CLAUDE_PLUGIN_ROOT}` changes on every update ("don't write state there"); `${CLAUDE_PLUGIN_DATA}` is per-user at `~/.claude/plugins/data/<id>/`, survives updates and is deleted on uninstall; `${CLAUDE_PROJECT_DIR}` is the project root. https://code.claude.com/docs/en/plugins/manifest-reference

## 2. Datomic-style / event-sourced fact model

### What Datomic actually does

- "A Datomic database is a set of immutable atomic facts called datoms." A datom is a five-tuple: entity id (E), attribute (A), value (V), transaction id (Tx), and "a boolean (Op) indicating whether the datom is being added or retracted." https://docs.datomic.com/whatis/data-model.html
- "An entity is a set of datoms that are all about the same E." https://docs.datomic.com/whatis/data-model.html
- "New transactions only Accumulate new data. Existing datoms never change." "Retractions state that an assertion no longer holds at some later point in time." https://docs.datomic.com/whatis/data-model.html
- "Transaction ids are themselves entity ids, so transactions can have datoms that describe them." This is where provenance (who, why) hangs in Datomic. https://docs.datomic.com/whatis/data-model.html
- Time filters: as-of ("ignoring any transactions after that point"), since ("only datoms added by transactions after that point"), history ("the present and the unfiltered past, including retractions"). https://docs.datomic.com/reference/filters.html
- Datomic records transaction time only. Valid time ("true from/until") has to be modelled as ordinary attributes, which is what a bitemporal design adds. UNVERIFIED against a Datomic page; it follows from the datom having a single Tx component.
- Event sourcing as referenced in IDEAS.md: https://learn.microsoft.com/en-us/azure/architecture/patterns/event-sourcing (linked from IDEAS.md, not re-read in this session).

### What to take and what to leave

Take: accumulate-only log; retraction/supersession as new events rather than edits; provenance attached to the event; "current state" as a derived view. Leave: per-attribute EAV rows, a schema-of-attributes layer, a query language. Full datoms pay off when attributes are open-ended and queried independently. A fact here has about fifteen known fields and is always read whole. EAV would turn every read into a pivot and every write into a dozen rows, with no user-visible benefit. **Verdict: overkill.**

### Minimal model

One event per line (JSONL), or one row in `fact_events` if SQLite is used later. The same shape serves both.

```sql
CREATE TABLE fact_events (
  event_id     TEXT PRIMARY KEY,         -- ULID or time+random; ordering key
  fact_id      TEXT NOT NULL,            -- stable identity across revisions
  op           TEXT NOT NULL,            -- assert | revise | supersede | expire | stale | unstale | violate | retract
  ts           TEXT NOT NULL,            -- ISO-8601 UTC, transaction time
  -- provenance (Datomic: datoms on the transaction entity)
  said_by      TEXT,                     -- person | claude | failure-observer
  session_id   TEXT,                     -- hook input session_id
  reason       TEXT,                     -- the "why"
  git_head     TEXT,                     -- commit at recording time (for commit distance)
  -- payload: full snapshot for assert/revise, NULL for the others
  kind         TEXT,                     -- rule | decision | how-it-works
  text         TEXT,                     -- one or two sentences, secret-scanned
  scope        TEXT,                     -- JSON: {"paths":["src/api/**"],"tools":["Bash"],"commands":["^npm "],"keywords":["deploy"]}
  enforcement  TEXT,                     -- remind | ask | block
  deny         TEXT,                     -- JSON: optional matcher on tool input, used when enforcement = block
  expires_when TEXT,                     -- JSON typed condition, see section 4
  anchors      TEXT,                     -- JSON: [{"path":"Makefile","symbol":"dev","sha":"<blob hash>"}], see section 3
  supersedes   TEXT                      -- fact_id this one replaces (op = supersede / assert)
);

CREATE VIEW facts_current AS
SELECT s.*,
       (SELECT COUNT(*) FROM fact_events v WHERE v.fact_id = s.fact_id AND v.op = 'violate') AS violations,
       (SELECT e.op FROM fact_events e WHERE e.fact_id = s.fact_id
          AND e.op IN ('stale','unstale') ORDER BY e.event_id DESC LIMIT 1) = 'stale'       AS is_stale
FROM fact_events s
WHERE s.op IN ('assert','revise')
  AND s.event_id = (SELECT MAX(e.event_id) FROM fact_events e
                    WHERE e.fact_id = s.fact_id AND e.op IN ('assert','revise'))
  AND NOT EXISTS (SELECT 1 FROM fact_events x WHERE x.fact_id = s.fact_id
                  AND x.op IN ('expire','retract'))
  AND NOT EXISTS (SELECT 1 FROM fact_events x WHERE x.supersedes = s.fact_id);
```

How each requirement is met:

| Requirement | Mechanism |
| --- | --- |
| Identity + history | `fact_id` is stable; every change is a new event; history is `WHERE fact_id = ?`. |
| Supersession | New fact asserted with `supersedes = <old id>`; the old one drops out of the current view but stays in the log. This is the spec's "replace an outdated line instead of adding one that contradicts it". |
| Provenance | `said_by`, `ts`, `reason`, `session_id`, `git_head` on every event. |
| Expiry | `expires_when` typed condition; the sweep appends an `expire` event with the evidence in `reason`. |
| Scope | `scope` JSON, matched in the hook. |
| Enforcement + violation count | `violate` events counted in the view; escalation rule (for example remind -> block after N) lives in code, and each escalation is a `revise` event so it is auditable. |
| Staleness | `anchors` checked by the sweep; `stale` / `unstale` events. |
| "As of" queries | Filter events by `ts` before folding. |

In the JSONL variant the "view" is a 20-line fold in the hook script. The model is transaction-time only, plus one valid-time field (`expires_when`). True bitemporality (correcting when a fact *was* true in the past) has no use case in the spec.

Compaction: an append-only log grows. The spec forbids squashing git history, not the log, but rewriting the log loses the audit trail; at the expected event rate it is not needed.

## 3. Staleness detection "because the code moved"

### Techniques

| Technique | What it detects | Source | Cost here (local, 5-commit repo) |
| --- | --- | --- | --- |
| Anchor path exists (`fs.existsSync`) | File or folder deleted or moved | - | well under 1 ms |
| Anchor content hash (`git hash-object <file>` or a SHA-256 in-process) vs stored hash | File changed since the fact was recorded | https://git-scm.com/docs/git-hash-object (not fetched; command run locally) | 1 ms |
| Referenced name still present: Makefile target, `package.json` script, symbol text (substring/regex search in one file) | "use `make dev`" after the target is renamed | - | under 1 ms per file |
| `git diff --name-status -M <recorded_head> HEAD` | Which anchored files were renamed (R), deleted (D) or modified (M) since recording, in one call. "`-M`... The default similarity index is 50%." | https://git-scm.com/docs/git-diff | 2 ms |
| `git log --follow -- <path>` | Rename chain of one file: "Continue listing the history of a file beyond renames (works only for a single file)." | https://git-scm.com/docs/git-log | 3 ms |
| `git log -S<string>` (pickaxe) | The commit where a symbol/string appeared or disappeared: "differences that change the number of occurrences of the specified string". `-G<regex>` matches changed lines instead. | https://git-scm.com/docs/git-diff | 4 ms; scales with history size |
| `git log -L :<funcname>:<file>` | History of one function's line range | https://git-scm.com/docs/git-log | not measured; implies patch generation |
| Commit distance: `git rev-list --count <recorded_head>..HEAD -- <path>` | "N commits touched this file since the rule was written" as a soft signal | https://git-scm.com/docs/git-rev-list (not fetched) | about 2 ms |

The timings come from a toy repository and say nothing about a large monorepo; `-S` and `--follow` walk history and will be slower there. Treat them as sweep-only.

### Proposed anchor

`{path, symbol?, sha, recorded_head}` where `sha` is the hash of the file (or of the matched line/block when `symbol` is set). Check order:

1. Path missing -> use `git diff --name-status -M recorded_head HEAD` to find a rename target. One R-status hit with the symbol still present: append a `revise` event with the new path (auto-repair). Otherwise: `stale`.
2. Path present, hash equal -> fresh.
3. Path present, hash differs, symbol still found -> fresh, refresh hash (the file changed but the thing the fact names is still there).
4. Symbol gone -> `stale`, and surface it to the person: staleness of meaning ("this rule no longer makes sense") needs a human or model judgment; the plugin can only detect that the anchor broke.

A stale fact should not be silently dropped or silently injected: inject it with a "may be outdated: `<evidence>`" marker and ask.

### Prior art

- **Swimm Auto-sync** (their own description): tracks code snippets and "smart tokens or paths"; weighs line markers, line numbers, change size and the file's version-control history; when code only moved it updates and "we actually don't notify the user at all"; when it lacks information it would "rather ask you to reselect a snippet than offer a strange suggestion"; it analyses full file history so shallow clones are not supported; runs as a CI check or locally before commit. https://swimm.io/blog/how-does-swimm-s-auto-sync-feature-work . Feature page: https://docs.swimm.io/features/keep-docs-updated-with-auto-sync/ (link found on their docs site, page not read). The steps above are a cut-down version of the same idea: auto-fix the trivial case, ask in the ambiguous one.
- **Claude Code path-scoped rules**: `.claude/rules/*.md` with `paths:` glob frontmatter, loaded "only when Claude works with matching files". Scoping only; no staleness mechanism. The docs' advice is manual: "Review your CLAUDE.md files... periodically to remove outdated or conflicting instructions." https://code.claude.com/docs/en/memory
- **Cursor rules**: glob-scoped rule files with frontmatter. UNVERIFIED: the documentation URL redirected to an unrelated host during this session and was not followed.
- **Aider conventions, Sourcegraph, CodeQL**: not investigated; no claim made. UNVERIFIED that any of them anchors prose rules to code.

### Hook budget

- There is no few-hundred-millisecond hard limit: command hooks default to a 600 s timeout, lowered to 30 s on `UserPromptSubmit`. The budget is a UX choice. Matching hooks for one event "run in parallel". https://code.claude.com/docs/en/hooks
- Hooks can also run detached: `async: true` "runs in the background without blocking". https://code.claude.com/docs/en/hooks
- Node startup alone is about 50 ms here (local), so each hook invocation has that floor.

| Where | What fits |
| --- | --- |
| `PreToolUse` / `UserPromptSubmit` (per call) | Fold the log, match scope, re-check existence + hash of the anchors of the few facts about to be injected. No history walks. |
| `SessionStart` sweep (sync or `async`) | All anchors, one `git diff --name-status -M` per distinct `recorded_head`, expiry conditions, auto-repair, write `stale` / `expire` events, regenerate Markdown. |
| On demand (skill / command) | `--follow`, `-S`, `-L` to explain why a fact went stale. |

`SessionStart` hooks "run again on resume", and `FileChanged` / `CwdChanged` events exist but have no decision control ("used for side effects"). https://code.claude.com/docs/en/hooks

## 4. Expiry conditions

"Leave that page alone until the redesign is merged" has to be turned into a typed condition at write time (by the model, confirmed by the person), then checked by code.

| Type | Stored as | Deterministic check | Network |
| --- | --- | --- | --- |
| Date reached | `{"type":"date","at":"2027-01-15"}` | Compare with the clock | No |
| Branch merged | `{"type":"git_merged","ref":"redesign","into":"main"}` | `git merge-base --is-ancestor redesign main`: "exit with status 0 if true, or with status 1 if not. Errors are signaled by a non-zero status that is not 1." https://git-scm.com/docs/git-merge-base . Equivalent listing: `git branch --merged` lists "branches whose tips are reachable from" the commit. https://git-scm.com/docs/git-branch | No (uses local refs; may be out of date until the next fetch) |
| PR merged | `{"type":"pr_merged","pr":123}` | `gh pr view 123 --json state,mergedAt` (fields exist per https://cli.github.com/manual/gh_pr_view) | **Yes**: GitHub API, needs `gh` installed and authenticated |
| Path exists / removed | `{"type":"path_absent","path":"src/legacy/"}` | `fs.existsSync` | No |
| Text gone / present | `{"type":"text_absent","path":"package.json","pattern":"\"webpack\""}` | Read one file, substring test | No |
| Commit landed | `{"type":"commit_reachable","sha":"..."}` | `git merge-base --is-ancestor <sha> HEAD` | No |
| Command exit status | `{"type":"command","run":"npm run check:redesign"}` | Exit code | Depends on the command |
| Needs judgment | `{"type":"manual","hint":"when the client signs off"}` | None. Surface at SessionStart as a question; a `prompt`/`agent` hook could judge it, non-deterministically. https://code.claude.com/docs/en/hooks | Model call |

Caveats:

- **Squash and rebase merges break reachability.** `--merged` and `--is-ancestor` are defined purely by reachability of the branch tip (git-branch page above); after a squash merge the tip is not an ancestor of `main`. (Inference from the definition; the git docs do not mention squash.) Fallbacks: the branch no longer exists locally and in the cached remote refs (weak signal, then ask the person), or `pr_merged`.
- **`gh` is a network call.** The spec says the README "must explain every network call that we might make" (INSTRUCTIONS.md). Either leave `pr_merged` out of the MVP or make it opt-in and document it. The plugin manifest also has a `network.hosts` field that declares (but does not enforce) the hosts a plugin reaches. https://code.claude.com/docs/en/plugins/manifest-reference
- **Stored commands are an injection path.** A string written into memory during one session and executed automatically in a later one is remote code execution by way of a poisoned fact (for instance text Claude read from a web page or a dependency). Recommendation: do not ship the `command` type in the MVP; the fixed check types above cover the spec's example.
- **Unknown / errored check is not "expired".** Exit status other than 0/1 from `merge-base`, a missing ref, or a non-git project must leave the rule active and flag it.
- Expiry is an appended `expire` event with the evidence, so it is reversible and visible in history.

## 5. Ontologies / OWL for deterministic domain validation

### What it would take

- **Profiles** (W3C): OWL 2 EL has no cardinality restrictions and no functional object properties; OWL 2 QL supports neither; OWL 2 RL supports "at-most 0/1 cardinality" and functional properties and "can be implemented using rule-based reasoning engines". So "User has only one Address" needs RL or full OWL 2 DL. https://www.w3.org/TR/owl2-profiles/
- **Semantics are the wrong shape for validation.** OWL uses the open-world assumption and "does not make the assumption that different names are names for different individuals." Given a functional property with two values, a reasoner infers the two values "must refer to the same individual"; it reports an inconsistency only if they are also declared different. https://www.w3.org/TR/owl2-primer/ . A `User` with two `Address` fields is therefore not a violation to an OWL reasoner without extra axioms.
- **SHACL has the right semantics**: "a language for validating RDF graphs against a set of conditions"; `sh:maxCount`: "If the number of value nodes is greater than $maxCount, there is a validation result." https://www.w3.org/TR/shacl/
- **Reasoners / validators and their install cost:**
  - owlready2 bundles modified HermiT and Pellet; both are Java, so a JVM is required. https://owlready2.readthedocs.io/en/latest/reasoning.html
  - ELK: Java, EL profile only (so no cardinality anyway). UNVERIFIED in this session (project page not fetched).
  - pySHACL: "pure Python", `pip3 install pyshacl`, Python >= 3.8, depends on rdflib and OWL-RL; CLI exits 0 conformant / 1 non-conformant. https://github.com/RDFLib/pySHACL
  - None is embeddable with zero install. A pure-JS SHACL or OWL-RL engine vendored into the plugin might exist; not investigated, UNVERIFIED.

### The core problem

A hook sees a tool call: a file path and a text diff (`tool_input.file_path`, `old_string`, `new_string`, or a Bash command). https://code.claude.com/docs/en/hooks . A reasoner needs assertions ("class `User` has properties `billingAddress`, `shippingAddress`, both of type `Address`"). Getting from one to the other deterministically requires, per language and per framework, a parser plus a mapping from code constructs to domain terms (is a second address a field, a relation table, a migration, a JSON column, a DTO?). No lightweight general tool does this; using a model for the extraction step removes the determinism that was the point. **There is no credible lightweight way for a hook to validate an arbitrary code edit against an ontology deterministically.**

### Cheaper deterministic alternatives

| Alternative | Fits spec line | Install | Notes |
| --- | --- | --- | --- |
| Deny rule on tool input in `PreToolUse` (regex on Bash `command`, glob on `file_path`, regex on new content) | "block the action rather than repeat the reminder" | None | `permissionDecision: "deny"` with a reason shown to Claude, or exit code 2; exit 2 "can't be overridden". Decisions `ask` and `additionalContext` give the softer rungs of an escalation ladder. https://code.claude.com/docs/en/hooks |
| ast-grep rule | "Back an instruction with a check, such as... a lint rule" | Rust binary; rules are YAML, parsing by tree-sitter. https://ast-grep.github.io/guide/introduction.html | Structural, so "class User with more than one field of type Address" is expressible per language. Use only if already installed. |
| Semgrep rule | same | pipx/uv/brew/Docker, Python >= 3.10, Windows "beta". https://docs.semgrep.dev/getting-started/quickstart | Heavier than ast-grep. |
| Generated test in the project's own framework | "Back an instruction with a check, such as a test" | None beyond the project's toolchain | The model writes it once, the person reviews it, the project's runner executes it. The fact stores a pointer to the test as its anchor. Best fit for domain invariants. |

The docs make the same split: "If a rule must hold every time... add it to the plugin as a hook rather than a skill." https://code.claude.com/docs/en/plugins/components.md

### Verdict

- **MVP: no.** Install cost, wrong default semantics, and the code-to-assertion gap.
- **Roadmap: not as OWL.** The useful kernel of the idea is "some facts are hard invariants and should be machine-checked". Deliver that as a fact with `enforcement: block` and a `deny` matcher (MVP), then "backed by a generated test or ast-grep rule" (the spec's own extension item).
- **Nowhere:** a local ontology database with a reasoner in the hook path.

## 6. Secret hygiene

Spec: "The plugin must never keep anything between sessions that holds a secret (an `.env` value, a key, a token)." (INSTRUCTIONS.md)

### How the established tools detect secrets

- **gitleaks** (MIT, Go binary): rules are a Go regex, optional `secretGroup`, optional minimum Shannon `entropy`, `keywords` as a cheap pre-filter, and allowlists. https://github.com/gitleaks/gitleaks . The default config has 222 rules, 130 of them with an entropy threshold (local count on `config/gitleaks.toml` from master). The `generic-api-key` rule is: a name containing access/auth/api/credential/creds/key/password/secret/token, an assignment operator, then a 10-150 character value, with entropy >= 3.5. The `private-key` rule matches `-----BEGIN ... PRIVATE KEY-----`. https://raw.githubusercontent.com/gitleaks/gitleaks/master/config/gitleaks.toml
- **detect-secrets** (Yelp, Python): plugin detectors including `AWSKeyDetector`, `Base64HighEntropyString` (default limit 4.5), `HexHighEntropyString` (default limit 3.0), `KeywordDetector`, `PrivateKeyDetector`, `JwtTokenDetector`, plus filters to cut false positives. Stated limits: "This is not meant to be a sure-fire solution"; it will not catch multi-line secrets or "default passwords that don't trigger the KeywordDetector" such as `login = "hunter2"`. https://github.com/Yelp/detect-secrets
- **trufflehog** (AGPL-3.0, Go binary): "over 800 secret types"; a verified result means the credential was tested "against the service's API", which is a live network request using the secret; `--no-verification` turns it off. https://github.com/trufflesecurity/trufflehog . Not suitable: licence, binary, and network behaviour.

None of these can be a dependency of a zero-install plugin. Their detection ideas (and gitleaks' MIT-licensed regexes) can be reused.

### Recommended zero-dependency guard

One function, called on every free-text field before any write (log, Markdown, debug output), in this order:

1. **Project value denylist.** Read `.env`, `.env.*` (and any file the project's `.gitignore` names that parses as KEY=VALUE) at call time; collect values of length >= 8 that are not obviously benign (booleans, plain numbers, `localhost`, bare URLs without credentials). If the candidate text contains any of them: refuse. The values are held in memory only; never written, not even hashed (a hash of a low-entropy secret is itself a leak).
2. **Process environment denylist.** Same test against values of environment variables whose names match KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL.
3. **Known-format regexes.** A short vendored list of high-precision patterns from gitleaks: private key blocks, AWS access key ids, GitHub / Slack / Stripe / Anthropic / OpenAI style prefixed tokens, JWTs, URLs with a user name and password in them.
4. **Generic assignment + entropy.** The gitleaks `generic-api-key` shape with entropy >= 3.5, and bare tokens of 20+ characters above the detect-secrets thresholds.
5. **On a hit: refuse the write, do not redact-and-store.** Tell Claude to restate the fact without the value ("the staging key lives in `.env` as `STRIPE_KEY`"). Names of variables are fine; values are not. Redaction keeps the surrounding text, which can still carry half a secret.

Also required by construction, not by scanning:

- Never copy transcript text, tool output, or raw prompts into storage; store only the short, model-authored fact text that passed the guard. Hook input includes the user's prompt and tool inputs. https://code.claude.com/docs/en/hooks
- Scan free-text fields only. Structured fields the plugin generates itself (commit SHAs, content hashes, ULIDs) are 40-64 hex characters and would trip any hex-entropy rule.
- Failure-learning ("remember how the project really works") reads error output, which is where tokens in URLs and connection strings show up. Same guard, same refusal.
- If the store is inside the repository, a secret that slipped through gets committed and pushed. A store outside the repository limits the blast radius (see open questions).

### Known gaps

- Secrets that are not in an `.env` file or the environment and have no recognisable format: short or human-chosen passwords (detect-secrets' own `hunter2` example), secrets from a vault, CI settings, or another machine.
- Transformed secrets: base64- or URL-encoded copies of an `.env` value, a value split across two sentences, or a value quoted with different escaping.
- Multi-line secrets other than PEM blocks.
- `.env` parsing differences (quoting, `export`, multiline values, interpolation) can make the denylist miss a value. UNVERIFIED which dialect a given project uses; there is no single dotenv specification.
- False positives: long identifiers, hashes, UUIDs and file paths in fact text will sometimes be refused. Acceptable: the cost is a rephrase.
- Personal data is not covered by any of this.

## 7. Retrieval: which facts to inject

Expected corpus: tens to low hundreds of facts, each one or two sentences.

| Method | Verdict at this scale | Notes |
| --- | --- | --- |
| Glob match on paths | Use (primary) | Deterministic, explainable. `PreToolUse` supplies `tool_input.file_path`, "always absolute" (backslashes on Windows, so normalise). https://code.claude.com/docs/en/hooks |
| Tool name / command regex | Use (primary) | `tool_name` and Bash `tool_input.command` are in the hook input. Needed for facts like "use `make dev`, not `npm start`". https://code.claude.com/docs/en/hooks |
| Native `.claude/rules/*.md` with `paths:` | Use as a projection target, optional | Loaded by Claude Code itself when Claude works with matching files; survives compaction by reloading on demand; needs no runtime. Does not cover prompts, Bash commands, or blocking, and writes files into the user's `.claude/` directory. https://code.claude.com/docs/en/memory |
| Keyword overlap (plain JS: lowercase, tokenise, match against fact `keywords` and text) | Use (for `UserPromptSubmit`) | Good enough to pick candidates for task-scoped facts; no index needed for a few hundred short strings. |
| FTS5 + BM25 | Overkill | `bm25()` returns better matches as numerically lower values; k1 = 1.2 and b = 0.75 are hard-coded; per-column weights are supported; `ORDER BY rank` is the fast path; `porter` and `trigram` tokenizers exist. https://www.sqlite.org/fts5.html . FTS5 is compiled into Node's SQLite (section 1). The limit is statistical, not technical: BM25's term-frequency and document-length terms carry little signal over ~100 one-sentence documents (general IR reasoning, no source cited). |
| Embeddings | No | Needs either a local model (download, runtime) or a network call per prompt, which must be documented in the README and adds latency and cost to every turn. |
| Model sees an index of all candidate titles | Use (catch-all) | Inject a compact index (one line per fact: id, title, scope) at `SessionStart` via `additionalContext`, and let Claude fetch full text through a skill. Claude Code's auto memory works this way (`MEMORY.md` index capped at 200 lines / 25 KB, topic files read on demand). https://code.claude.com/docs/en/memory . Hook-injected text is capped at 10,000 characters per field. https://code.claude.com/docs/en/hooks |

Adequate design: deterministic filters decide (scope globs, tool, command regex); keyword overlap ranks within `UserPromptSubmit`; a capped index at session start covers what the filters miss. "Leave it out everywhere else" (spec) is then a property of the filters, which is testable. To avoid repeating the same reminder on every tool call, track which facts were already injected in the session. Each hook invocation is a separate process, so this needs a small per-session state file keyed by `session_id` (UNVERIFIED whether Claude Code offers a cheaper mechanism).

## Local checks

Run on Linux x86-64 (Arch-based), 2026-12-05.

| Command | Result |
| --- | --- |
| `node --version` | v25.9.0 (note: v25 is listed EOL at https://nodejs.org/en/about/previous-releases; LTS lines are 22, 24, 26) |
| `node -e "require('node:sqlite')"` | exit 0, no warning printed |
| `node -e` creating `DatabaseSync(':memory:')`, an `fts5` table, `select bm25(t)` | SQLite 3.54.1, FTS5 ok |
| `node -e` `pragma compile_options` filtered | `ENABLE_FTS3 ENABLE_FTS3_PARENTHESIS ENABLE_FTS5 ENABLE_MATH_FUNCTIONS ENABLE_RTREE` |
| `bun --version`; `bun -e` creating an `fts5` table via `bun:sqlite` | 1.4.4; FTS5 ok, SQLite 3.53.4 |
| `python3 -c "import sqlite3; ..."` (linuxbrew 3.14.4) | SQLite 3.54.1, FTS5 ok, compile options include `ENABLE_FTS5` |
| `/usr/bin/python3` (3.14.8), `/usr/bin/sqlite3 --version` | SQLite 3.54.0 for both |
| `which gh git jq deno ast-grep semgrep gitleaks` | gh, git 2.56.0, jq, deno present; ast-grep, semgrep, gitleaks absent |
| `claude --version`; `file` on the binary | 2.1.337; ELF 64-bit executable |
| Wall time: `node -e 0` / node + `node:sqlite` open + query / node fold of 2000-event JSONL (421 KB) | 52 ms / 52 ms / 59 ms |
| Wall time: `python3 -c "import sqlite3"` / `bun -e 0` / `jq -n 1` / `sh -c true` | 15 ms / 17 ms / 2 ms / 2 ms |
| Wall time, this repo (5 commits): `git rev-parse HEAD`, `git diff --name-status -M`, `git log --follow`, `git branch --merged`, `git merge-base --is-ancestor`, `git hash-object`, `git log -S` | 1-4 ms each |
| `curl` of gitleaks `config/gitleaks.toml`, `grep -c '^\[\[rules\]\]'`, `grep -c entropy` | 222 rules, 130 entropy lines |

Not tested: macOS, Windows, Node 22/24, Debian/Ubuntu system Python, large repositories.

## Open questions for the project owner

1. **Where does the store live?** In the repository (for example `.claude/<plugin>/facts.jsonl`: shared with the team through git, reviewable, but a missed secret gets committed and the plugin writes into the user's tree) or in `${CLAUDE_PLUGIN_DATA}` keyed by project (private, survives updates, deleted on uninstall, not shared, lost on a new machine)? The spec's "who said it" suggests team sharing; "never keep a secret" argues for out-of-repo.
2. **Is Node an acceptable hard requirement for blocking?** Recall can degrade to Markdown that Claude Code loads natively; a `PreToolUse` deny cannot. If the judging machine has no Node, enforcement silently does nothing. Is a POSIX `sh` + PowerShell fallback worth building, or a README prerequisite enough?
3. **May the plugin write into `.claude/rules/`?** It gives free path-scoped recall but puts generated files next to the user's own rules. Alternative: inject everything through hooks and write nothing under `.claude/`.
4. **Is `gh` (network) allowed for expiry checks?** If yes it must be opt-in and documented in the README. If no, squash-merged branches fall back to asking the person.
5. **Escalation policy for repeated violations:** after how many `violate` events does a rule move from remind to ask to block, and can the plugin escalate by itself or only propose it?
6. **Who confirms a new fact?** IDEAS.md proposes a yes/no/discuss dialog on every write. That costs an interruption per fact; is silent capture with a reviewable list acceptable for low-enforcement facts?
7. **Refuse or redact on a secret hit?** This note recommends refusing the write. Redaction is friendlier but keeps surrounding text.
8. **Windows:** in scope for the hand-in? It changes path normalisation, the default hook shell, and the Node assumption.
9. **Ontology idea:** is reframing it as "invariants with a deny matcher now, a generated test or ast-grep rule later" acceptable, or is an ontology demo wanted for its own sake?

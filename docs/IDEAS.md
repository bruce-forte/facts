# Claude Facts Engine

> [!INFO]
> This document contains ideas that came into mind after reading the [INSTRUCTIONS](./INSTRUCTIONS.md) file. The overarching theme is how to ensure that Claude knows about facts / rules for the project it is working on, and how to keep it up to date and preventing it from going stale.

## Fact Storage

[Datomic](https://www.datomic.com/) is an immutable database, that follows the state = identity + changes over time idea by Rich Hickey, the creator of Clojure. The main idea is that all things have an _identity_, and over time _facts_ about that entity change. The database stores the changes over time, and if we want to see the latest _state_ we just look at the last _change_. For example I can change my name any time. I am still me, but my name changed, and this lineage can be reconstructed from the database. This is similar to the [Event Sourcing](https://learn.microsoft.com/en-us/azure/architecture/patterns/event-sourcing) pattern.

### How it applies here

We'd like to store facts about the project the user is currently working on, and see how those facts changed over time. This can help us determine if the fact is deteriorating (should we delete it?), and also to change details about it.

For example if we produced an algorithm that was stored in `file.x` and then we moved it to `file.y` then we need to update the knowledge about the algorithm.

We can't (and shouldn't) use Datomic, but we can adopt the pattern. We'll probably need an embeddable solution (like SQLite)

## Connecting facts with code

In another project (avilable locally at @../../bgfinder/ contains hooks that ensures that the agent considers the guidelines (files that contain best practices about certain dopics). Each guideline is a `.md` file that contains frontmatter like this:

```
---
# This is a generic guideline that can be shared across projects
type: generic
keywords: architecture, documentation, diagrams, ADR
paths: "docs/architecture/**"
related: ./documentation.md, ../adr/, ../../CONTEXT.md, ../domain-model.md
---
```

or

```
---
# This guideline is specific to the language the project uses, only share it for projects using the same language
type: language-specific
keywords: kotlin, clean-code, solid, domain-model, arrow, coroutines, vertx, extension-functions, kdoc
paths: "**/*.{kt,kts}"
related: ./clean_code.md, ./domain_model.md, ./solid.md, ./testing.md, ../research/kotlin_best_practices.md
---
```

The idea that we can take from that project (apart from the hook-based enforcement) is the way information is paired with code. In the case above we have glob patterns in `paths` that determines when the guideline file is checked. In case of the Kotlin guidelines for example if `kt` or `kts` files are touched by the agent, the `kotlin.md` file is loaded.

## Maintaining facts

Each fact has a lifecycle and how we create them might differ from how we use them. The [CQRS](https://martinfowler.com/bliki/CQRS.html) pattern applies here. How (and when) we create/write facts will probably differ from where/how we read them.

Reading a fact will be part of a hook probably (see the preliminary [architecture diagram](./research/facts.json)) that uses MCP (see below) to access the local fact database.

Writing a fact will probably be triggered by a decision model during an user interaction. The idea is that the agent prepares the fact that it is about to record and will present the user with a dialog where the user can verify that the fact is correct, and can choose yes/no/talk about this to iron out the details of what will be saved.

## Dispatching

There will probably be multiple kinds of facts that we'll record with different characteristics and storage mechanisms (the following are initial ideas):

- Rules: things about the project that the agent needs to recall and inject into the context when necessary (like "use `make dev` to start the dev server") that contain directives about how to perform certain things
- Guidelines: detailed guidelines about how to design the architecture or write code with "Do / Don't Do" examples that the agent can follow
- Ontologies: hard facts about the _domain_ and connections between the entities in the system that can be used to deterministically validate whether a change will violate a domain rule. (like "Use has only one Address")

## Determinism and Ontologies

We can use Ontologies like [OWL](https://en.wikipedia.org/wiki/Web_Ontology_Language) and a local ontology database to record facts about the project the user is working on then use hooks to validate that a certain change doesn't violate these.

## MCP

If we use MCP what makes sense is to use the stdio transport as we won't have a persistent server locally.

## Projections

It is possible that the best way to _store_ a fact about a project is not the best way to make it available for Claude. For example it is possible that querying a local ontology database will not be as efficient as _rendering_ the facts into markdown files and using hooks to inject these into the context at the right time. We need to research this.

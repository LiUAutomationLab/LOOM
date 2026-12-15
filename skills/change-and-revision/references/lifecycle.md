# Lifecycle: statuses, versions, proposals and protected values

## Statuses (drawings and documents)

`draft`, `in-review`, `released`, `superseded`, `withdrawn`, `as-received`, `archived`, `live`.

- **draft** and **in-review** may be edited. In review, say what changed since the reviewer last looked.
- **released**: a person's decision. Only a person sets it. A released drawing must let someone make the part from it alone. It is
  never edited: a change is a new revision (A -> B) with status draft that supersedes the old one, and a person releases it. A
  run that changes a drawing released since the run began is refused when it is applied.
- **superseded** and **withdrawn**: read them for history, never cite them. `kg.issues` flags a reference to one.
- **as-received**: a document from outside (a supplier's or a customer's). It is kept as it came, and an answer to it is a new
  document.

A model (`.mt` part or assembly) has no release status of its own. What is released is the drawing or the specification that cites
it, so a change to a model whose drawing is released needs that drawing's revision too.

## Versions (Agentic > Versions)

- Each User Library project can keep a history: one version per save, once a person starts it on Agentic > Versions.
- `/checkpoint <message>` saves a named version of the saved file. An unsaved draft is offered a save first.
- Checkpoint > Restore opens an old version as a draft; nothing is overwritten until it is saved.
- A Chat change saved after a checkpoint offers "Restore the version before this change".
- Branches hold concepts and agent work (`concept-b`, `agent/run-12`). Your files change only on a merge a person approves.

## Proposals

- `/proposal <task>` (or `/agent`) hands the task to a design agent on the open model. Its result comes back on Agents > Proposals
  as an edit script and a model diff.
- `/variant <2-3> <task>` makes two or three proposals to compare side by side.
- A person applies a proposal, or rejects it with a reason, and the reason is kept as a lesson.
- A planned citation (`doc.bind`) travels with the proposal and is applied with it.

## Protected values (`<project>/harness/protected.json`)

    {"rules": [{"pattern": "parameters.minBendRadius", "reason": "shop tooling"},
               {"pattern": "*.status", "forbid": ["released"], "reason": "release is a person's decision"}]}

- A pattern matches a symbol path or any tail of it: `holeDiameter` matches `parameters.holeDiameter`.
- A rule without `forbid` refuses any change to what it names, including its removal. With `forbid`, it refuses only the values
  listed.
- The check runs on the model diff, so it holds whichever command made the change. The draft tools undo the step, and the run's
  guards fail a proposal that touches a protected value.
- No agent tool writes this file. Read it with `project.rules`.

## Downstream, where to look

| What | How to find it |
|---|---|
| Modules that read a module inside the file | `/explain <module>` ("Used by"), `draft_state` |
| Files that read a part | the assemblies that place it (the project's assembly files, the Browser's Components) |
| Requirements and documents that limit a parameter | `doc.references <Model>.<parameter>`, `doc.trace` |
| Values cited from tables | `evidence.read`; after a table revision, `doc.table_diff` |
| Knowledge objects on an element | `kg.governing`, `kg.list` |
| Studies that vary a parameter | the Optimise workspace's studies for the model |

## Effectivity (SPS2027 bridge)

A decision applies from a point onward: from a serial number, a date, or a lot. In the Documents, an accepted decision says where it
applies (`applies when "serial 0400 and later"`). A document type whose profile says `effectivity "required"` flags an accepted
decision without that line as an error. A proposal in a mail or in minutes only proposes. Accepting it is an act, recorded in a change order or
a concession: who decided, when it was signed, and when it takes effect. When a change applies only to new builds, say so, and
leave the old revision valid for the parts already made.

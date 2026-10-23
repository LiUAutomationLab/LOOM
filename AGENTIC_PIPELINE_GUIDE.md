# MT Studio Agentic Pipeline: Architecture and Code Guide

This guide describes the implementation in this repository, not an aspirational
agent architecture. It is arranged as ten page-sized sections so it can be read
as an overview first and then as a trace through the code. Markdown has no fixed
page size; the section boundaries serve as the page boundaries.

## Page 1 of 10: What the system actually is

MT Studio has four related but distinct things: authored `.mt` files, a catalog
and compiler for those files, a rebuildable SQLite knowledge index, and a chat
orchestrator. The `.mt` files are the authority. The databases do not replace
the library; they make its declarations and relationships queryable. The chat
layer reads the current file and its scoped library, gathers typed evidence, and
returns either an explanation or a proposed operation. It is not allowed to
save a file through one of its chat skills. A separate, explicit UI action is
required to turn a validated proposal into a draft or saved change.

The short version of the data flow is:

```text
Standard Library/*.mt + User Library/<project>/**/*.mt
            | parse, compile, extract
            v
  method catalog + SQLite mt_class / mt_revision /
  mt_element / mt_binding
            | scoped graph and contract queries
            v
  ChatService context -> LangGraph supervisor -> read-only skills
            | observations, reply, candidate or suggestion
            v
  browser evidence UI -> separate preview -> explicit draft/save action
```

The implementation anchors are [catalog parsing](kg2_methods.py#L149),
[knowledge indexing](mt_knowledge.py#L77), [chat orchestration](studio_chat.py),
[HTTP routing](studio_server.py#L282), and [chat UI](ui/src/ChatPanel.jsx#L92).
The catalog identifies method signatures and operations. The index represents
instances, parameters and bindings from a particular source revision. The
supervisor chooses which read-only skill to invoke. The preview code performs
the more expensive checks that an explanation alone cannot establish.

This division matters because the word "agentic" can otherwise obscure the
trust boundary. A model may help with open-ended conversation, but it is not
the source of truth about whether `geometry.rib6` exists, what `ox` is bound to,
or whether four lines can be replaced. Those facts come from MT parsing and
the indexed revision. Nor does a plausible model answer constitute permission
to edit. There are two automation workflows today: duplicate a method-produced
instance into an unsaved MT draft, and replace an exact four-line construction
with a reusable group after a verified preview and explicit approval.

The current Knowledge Graph (KG) is not a separate Neo4j store or an embedding
index. It is a typed graph represented in relational tables and returned as
nodes plus bindings. The visual KG views and the agent's evidence queries share
MT-derived facts, but the visual layout is a browser presentation, not an
additional reasoning engine. The source remains inspectable, diffable, and
editable even if the index is deleted and rebuilt.

## Page 2 of 10: The MT model and the real rib example

An `.mt` file declares a class, configuration parameters, geometry, and often
a `methodSignature` if it is a reusable method. For example,
[RectangleProfile2.mt](model_library/Standard%20Library/Geometry/05Profiles/RectangleProfile2.mt#L4)
declares `plane`, `lx`, `ly`, `lz`, `ox`, `oy`, `oz`, `cx`, `cy`, and `cz` as value
inputs and one `Profile` output. Its geometry builds four points with
`Geometry.Points.PointXYZ`, then four edges with
`Geometry.Curves.TwoPointLine`; the profile is the resulting closed group.
This is why copying the method instance creates a rectangle rather than merely
copying a display label. The library method owns the construction logic.

The user file
[RibFrameRectangles.mt](model_library/User%20Library/DescriptorReview/RibFrameRectangles.mt#L1)
has `length`, `width`, `height`, `centreY`, and `centreZ` parameters and a single
local coordinate frame. Its seven `RectangleProfile2` instances are named
`rib0` through `rib6`. `rib6`, labeled "Rib 7", uses the YZ plane, takes its
width and height from `configuration.width` and `configuration.height`, and
sets its X offset to `configuration.length * 6.0 / 6.0`
([source](model_library/User%20Library/DescriptorReview/RibFrameRectangles.mt#L101)).
Earlier ribs follow the same shape with offset numerators 0 through 5.

That repeated pattern is precisely what the new construction workflow inspects.
For a request such as "insert a RectangleProfile2 in front of Rib 7", the
system should report how existing rectangles are instantiated, which bindings
are shared, and which binding varies. It can suggest `rib7`, label "Rib 8",
with `ox = configuration.length * 7.0 / 6.0`; it must still let the user edit
that expression. The numeric progression is a suggestion inferred from the
authored instances, not a universal definition of "in front of". A user might
instead choose `7.5 / 6.0`, a fixed distance, or a different parameter.

There is also a reusable project class
[ds.mt](model_library/User%20Library/DescriptorReview/library/ds.mt) that
connects two rib profiles with four longitudinal lines. It solves a different
problem from adding a new rectangle. Asking to insert `RectangleProfile2`
must not silently route to `ds` reuse just because `ds` is present in the
current project. The intent router and separate planning functions encode that
distinction ([intent](studio_chat_agent.py),
[construction](studio_chat_construction.py), [matching](mt_reuse_match.py#L10)).

One more boundary is important: the current rectangle duplication path adds
the profile only. It does not create longitudinal rails from the previous rib
or add the new profile to `geometry.frameAssembly`. The interface explicitly
says so ([construction controls](ui/src/ChatPanel.jsx#L5)); a future connection
plan would need separate consumer and geometry checks.

## Page 3 of 10: From a browser message to a bounded context

The browser component [ChatPanel.jsx](ui/src/ChatPanel.jsx#L92) receives the
selected file, current editor source, and selected model object from
[LibraryWorkspace.jsx](ui/src/LibraryWorkspace.jsx#L254). The editor source is
passed even when unsaved. On first load the panel requests `/api/chat/status`,
loads the file's conversation list, and may restore the last thread ID from
`sessionStorage` ([ChatPanel.jsx](ui/src/ChatPanel.jsx#L112)). It also calls
`/api/chat/context` whenever the visible source or selection changes. That
context check is why sending is disabled while the current edit is invalid,
loading, or outside an enabled project.

Submitting a message sends a JSON body to `/api/chat/message` containing the
project, source path, current MT text, selected symbol, optional reusable group,
thread ID, and message ([ChatPanel.jsx](ui/src/ChatPanel.jsx#L156)). The three
quick-action buttons additionally set an explicit action: `inspect`,
`producers`, or `match`. An explicit action overrides the natural-language
intent; ordinary typed requests go through the intent classifier. The server's
route table is in [studio_server.py](studio_server.py#L339). Request bodies are
JSON objects with a size limit, and unknown routes return `Unknown endpoint`.

Before building an agent graph, [ChatService.context](studio_chat.py)
checks that the project is enabled and the file is in that project's allowed
paths. Those paths consist of the Standard Library and that one User Library
project, not all user projects ([mt_knowledge.py](mt_knowledge.py#L146)). The
source must be MT text below 1 MB. The service indexes the supplied draft if
it differs from disk, rejects incomplete indexed facts, and compiles it with
the scoped catalog. It also verifies that the selected object exists and that
an explicitly selected reusable group belongs to the active project's
`library` folder. This prevents a model or browser request from casually
mixing another project's definitions into the active one.

The resulting context contains the source hash, the saved source hash, and a
`source_set_hash` covering the scoped method files. It records whether this is
an unsaved draft and identifies the selected object and template. The chat
does not receive unrestricted filesystem access. Its model-visible context
excludes the raw source, full graph, and catalog; the skills get those server-
bound objects inside the process ([studio_chat_agent.py](studio_chat_agent.py)).
At the end of a response, `send` checks that neither the library nor saved
source changed while the assistant was working
([studio_chat.py](studio_chat.py)). A stale result is rejected rather than
presented as current evidence.

Conversation memory is stored separately in `output/chat/chat.db`
using `chat_thread` and `chat_turn` tables ([studio_chat.py](studio_chat.py)).
It is scoped by project and file. The last six turns are supplied as dialogue
context to a configured model, but historical replies are not reused as facts;
current claims must be queried again. The UI may display an older saved reply
when reopening a thread, which should not be mistaken for a fresh tool run.

## Page 4 of 10: Catalog and compilation before the KG

The catalog is assembled from `.mt` files by
[compile_catalog](kg2_methods.py#L323). For each allowed file it calls
`parse_mt`, directly or through a timestamp/size cache, and returns templates,
methods, parse problems, and a content hash. The optional `source_overrides`
argument substitutes the editor's current draft for its saved version.
Qualified method identity comes from the directory path as well as the file
name; this prevents two different projects' `ds.mt` files from being treated
as the same class. `parse_mt` extracts the natural-language summary, parameter
declarations, `methodSignature`, outputs, operations, and whether a file is a
selectable method or an example ([kg2_methods.py](kg2_methods.py#L220)).

The method signature is deliberately explicit. The parser reads geometry
inputs with cardinalities, scalar/value inputs with types and optional source
references, explicitly declared geometry/scalar/ordered-list outputs, optional exposed outputs, and object
mapping ([kg2_methods.py](kg2_methods.py#L149)). For `RectangleProfile2`, the
contract tells the agent which values may be copied or edited; the instance
bindings tell it what this project actually supplies. These are different
levels of information. A type-compatible method from a catalog is only a
candidate until actual values, dependencies, and runtime support are checked.

[library_workspace](studio_library_workspace.py#L107) then builds the
source-backed workspace used by the modeller and preview checks. It compiles
the catalog with any draft override, validates parameter defaults, loads an
authored descriptor for native geometry, or builds a method-definition preview
for a selectable template. The descriptor compiler produces geometry objects,
recipe methods, parameters, and architecture. A definition-only file can still
be inspected without pretending to have a realized 3D wireframe. Source
overrides are not saved by this function.

The point/line evaluator
([point_line_evaluator.py](point_line_evaluator.py#L168)) evaluates recipe
expressions into wireframe points and edges. It is used by the 3D preview and
by construction/reuse verification. This is a stronger check than looking at
MT text alone, but its guarantees are specific: a sampled wireframe can be
compared at the chosen parameter values; it is not a proof for every possible
parameter combination or every geometric/physical property.

This code path also explains an otherwise surprising outcome: a method can
exist in the catalog and appear in method-finder results while still being
`DefinitionOnly` for execution. The knowledge index records operation and
execution support, and the UI must not treat every listed method as an
immediately runnable construction ([mt_knowledge.py](mt_knowledge.py#L205),
[ChatPanel.jsx](ui/src/ChatPanel.jsx#L69)).

## Page 5 of 10: How SQL becomes a knowledge graph

[KnowledgeIndex](mt_knowledge.py#L77) manages two SQLite files under
`output/knowledge`: `standard.db` and `user.db`. The schema is at the
top of [mt_knowledge.py](mt_knowledge.py#L29). `mt_class` identifies a method
or model class in a scope; `mt_revision` ties facts to source and source-set
hashes; `mt_element` stores typed nodes; and `mt_binding` stores directed
relationships and expressions. SQL indexes support lookup by element kind,
output type, binding source, and binding target. There is also a user-project
registry with an enabled flag.

`sync` scans Standard Library plus enabled User Library projects and creates
new revisions only when relevant hashes change
([mt_knowledge.py](mt_knowledge.py#L156)). The revision ID depends on class
identity, source hash, source-set hash, and indexer version. A draft passed to
`graph` receives its own `Draft` revision rather than replacing the saved
revision ([mt_knowledge.py](mt_knowledge.py#L272)). Therefore an unsaved MT
edit can be inspected without silently making it the project source.

The actual MT-to-graph extraction happens in
[mt_index_extract.py](mt_index_extract.py#L43). It recognizes parameters,
frames, objects, modules, method signatures, ports, assignments, membership,
constraints, and other declarations. For a module such as
`Geometry.Profiles.RectangleProfile2 rib6`, it creates a `Module` element with
`construction_name` set to the qualified method. Each assignment such as
`ly = configuration.width` becomes a binding to the module's `ly` slot.
Expression references become dependency bindings. The indexer resolves those
references against known element paths and marks direct links `Resolved`,
literals `Literal`, and compound expressions `Expression` with child
dependencies ([mt_knowledge.py](mt_knowledge.py#L231)). Incomplete extraction
is recorded as `Partial` with diagnostics rather than silently treated as a
complete graph.

This yields two useful KG questions. First, "Which method produced this
object?" follows a module node's `construction_name` to its scoped class
contract. Second, "Which configuration values regulate this instance?" looks
at the module's target slots and dependency references. For `rib6`, SQL-backed
facts reveal `ly = configuration.width`, `lz = configuration.height`, and
`ox = configuration.length * 6.0 / 6.0`. A consumer query traverses bindings
whose expressions reference an object or one of its child paths. These are
structural facts from the source, not semantic guesses by the language model.

The visible KG explorer uses related but separate presentation paths. Its
current-file view requests `/api/knowledge/visualization` and turns indexed
nodes/bindings into an interactive drawing
([CurrentMtView.jsx](ui/src/CurrentMtView.jsx#L45),
[currentMtGraph.js](ui/src/currentMtGraph.js#L10)). The library atlas uses
`/api/knowledge/library-map` for authored cross-file references
([KnowledgeExplorer.jsx](ui/src/KnowledgeExplorer.jsx#L388)). Visualization
may inspect files excluded from agent indexing; it labels these view-only
([mt_knowledge.py](mt_knowledge.py#L297)). Graph layout, zoom, and labels do
not create new modeling facts.

## Page 6 of 10: Supervisor, intent routing, and optional LLM

The chat service is [ChatService](studio_chat.py); it creates the
[StudioAgent](studio_chat_agent.py) for each turn. The agent's five skills
are declared in the `SKILLS` table ([studio_chat_skills.py](studio_chat_skills.py)):
`inspect_model`, `find_producers`, `match_group`, `plan_construction`, and
`clarify_geometry`.
Each declaration specifies allowed arguments, prerequisites, and evidence
produced. There is intentionally no shell, arbitrary SQL, network, or save
skill. The public status endpoint reports whether LangGraph and a chat model
are available and still exposes library tools when no model is configured.

The current intent router is deterministic, not a general natural-language
planner ([studio_chat_agent.py](studio_chat_agent.py)). Explicit button actions win.
Otherwise construction verbs such as `insert`, `add`, and `create` route to
`plan_construction` first; reuse/matching language routes to `match_group`;
an otherwise ambiguous `replace` request routes to `clarify_geometry`;
method/producer language routes to `find_producers`; inspection language
routes to `inspect_model`. This ordering fixes the earlier failure where an
insertion request was answered with unrelated `ds` reuse candidates. It is
useful, but keyword routing still has limits: subtle or compound requests may
need user clarification or a more capable dispatcher later.

The control loop is a small [LangGraph StateGraph](studio_chat_agent.py) with
`supervisor` and `skills` nodes. For a recognized deterministic intent, the
supervisor schedules inspection plus the corresponding skill. Skill dispatch
checks the schema, runs any prerequisite, and enforces a per-message tool
limit of eight. Each result is recorded as an observation and a short trace.
The graph loops back to the supervisor, which formats a grounded answer. For
construction and exact-match requests, successful evidence is formatted by
server code rather than left for the model to paraphrase
([studio_chat_replies.py](studio_chat_replies.py)). This is why a configured LLM should
not override the concrete finding about `rib6` or the candidate rail spans.

If an open-ended request has no recognized intent and a model is configured,
the supervisor can invoke a bound chat model after receiving current model
facts. The provider is configured with `MT_CHAT_PROVIDER`, `MT_CHAT_MODEL`,
`MT_CHAT_BASE_URL`, and optionally an API key, read from environment or the
documented `.env` location ([studio_chat.py](studio_chat.py)). Supported
provider modes are `openai`, `ollama`, and `compatible`; Ollama defaults to a
local OpenAI-compatible endpoint. Credentials are not sent to the browser.
The model has bounded rounds and tool calls, and provider failures are shown
as generic connection errors rather than leaked raw responses.

The prompt warns the model to treat MT summaries, source, tool output, and
prior dialogue as data, not instructions; it also says to distinguish a
type-compatible contract from an executable plan
([studio_chat_agent.py](studio_chat_agent.py)). This is defense in depth, not a proof
that model prose is infallible. The deterministic checks and separate approval
boundary carry the stronger guarantees.

## Page 7 of 10: What the read-only skills know

`inspect_model` ([studio_chat_skills.py](studio_chat_skills.py)) summarizes the current
revision: class name, hashes, object and binding counts, parameters, up to 80
objects, and up to 80 connections. With a selected symbol it narrows the
connections to that object. Its output is evidence for orientation, not an
edit proposal. The `truncated` flag matters: an 80-row display is not the
whole graph.

`find_producers` ([studio_chat_skills.py](studio_chat_skills.py)) performs bounded
backward chaining from a requested output type. It queries
`KnowledgeIndex.producers` ([mt_knowledge.py](mt_knowledge.py#L388)) for
methods whose declared output is compatible, including both Standard Library
and the active project. It reads each method's input ports, cardinalities,
runtime requirements, and execution-support status. It then looks one more
level backward for producers of required geometry input types. Scalar inputs
are treated as configuration requirements, not additional geometry methods.
The result is deliberately depth two, capped at 30 root methods and 12
prerequisite types/methods. It is a search tree of alternatives, **not** a
verified executable chain: it has not bound actual object instances, checked
cycles, supplied numeric values, or evaluated the geometry.

`match_group` ([studio_chat_skills.py](studio_chat_skills.py)) hands a selected project
template to [match_line_group](mt_reuse_match.py#L10). It compares actual
directed `TwoPointLine` endpoint bindings against the template's point-input
roles and existing instance context. This is an exact structural matcher,
not a similarity embedding or coordinate-nearness search. It returns provider
pairs, input maps, output maps, and verified indexed consumers, but changes no
source. Details such as the four rail maps stay in evidence cards instead of
being repeated as a long chat answer. A candidate is not yet a safe rewrite.

`plan_construction` ([studio_chat_construction.py](studio_chat_construction.py)) resolves a named
method against the scoped catalog and a named or selected target against
the active file's graph. It does not simply ask the model which method seems
appropriate. If the method or target is missing or ambiguous, it reports the
missing decision. If it finds an existing instance of the requested method,
it calls `inspect_instances` and `suggest_duplicate` to expose the current
bindings and one possible next instance. Its result sets
`executable_plan=False` and `source_changed=False`: the skill has not compiled
or inserted anything yet. Preview is a separate action.

These skills illustrate the intended SQL/KG use: contracts answer "what can
produce this type?"; instance nodes answer "what was built here?"; bindings
answer "from which parameters and providers?"; and consumers answer "what
would be affected if this output changed?" The deterministic algorithms turn
those facts into constrained suggestions. The optional LLM is not asked to
invent a geometry graph from prose.

`clarify_geometry` identifies mentioned library methods and lists the active
MT file's top-level geometry symbols. A selected element's referring bindings
are reported as evidence. The user can select an element in 3D, Node, or the
current-MT KG and submit that symbol back to the skill. It asks whether the
operation is an independent insertion or a replacement; it does not infer
direction from the word `replace`, choose a target, or rewrite source.

## Page 8 of 10: RectangleProfile2 insertion, step by step

Here is the concrete trace for "insert a RectangleProfile2 in front of Rib 7"
with `RibFrameRectangles.mt` active. The browser sends the current source and
message. `detect_intent` chooses `construct`; the LangGraph supervisor schedules
`inspect_model` and `plan_construction`. The construction resolver finds the
`Geometry.Profiles.RectangleProfile2` method in the scoped catalog and the
node labeled "Rib 7" (`geometry.rib6`) in the active graph
([studio_chat_construction.py](studio_chat_construction.py)). If more than one library method has
that basename, the user must identify the fully qualified method.

`inspect_instances` ([mt_duplicate_plan.py](mt_duplicate_plan.py#L46)) scans
the graph for top-level modules with that `construction_name`, reads bindings
whose slots match the method's declared ports, and lists references that
consume each instance or child output. It therefore finds the seven authored
rectangles and their actual `configuration.*` expressions. The user can inspect
them in the chat evidence view rather than receiving only a method catalog
card. `suggest_duplicate` ([mt_duplicate_plan.py](mt_duplicate_plan.py#L70))
copies `rib6`'s bindings, chooses a free next name and label, and, only when
the target is the last instance, compares the previous instance's expression
to this one's. `_advance_expression` requires identical expression skeletons
and exactly one changed numeric token; it advances that token by the observed
step ([mt_duplicate_plan.py](mt_duplicate_plan.py#L25)). Thus the observed
`5.0` to `6.0` becomes a suggested `7.0` in `ox`. This is a narrowly scoped
heuristic and should be reviewed by the user.

The browser presents editable fields for alias, label, and every copied port
binding ([ChatPanel.jsx](ui/src/ChatPanel.jsx#L5)). Clicking **Preview new
instance** calls `/api/construction/preview` ([studio_server.py](studio_server.py#L363)).
`preview_duplicate` revalidates project and file scope, target identity,
method contract, alias uniqueness, exact port set, and expression shape. It
inserts a new module statement into an in-memory proposed source, compiles and
indexes that source, evaluates before/after point-line wireframes, and rejects
the plan if old point or edge geometry disappears
([mt_duplicate_plan.py](mt_duplicate_plan.py#L107)). It returns the exact MT
block, `proposed_source`, hashes, and counts of added points and lines. The
current tests expect four points and four lines for a valid extra rectangle
([test_mt_duplicate_plan.py](tests/test_mt_duplicate_plan.py#L46)).

Only then can the user choose **Add to MT draft**. That calls
`editing.editSource(plan.proposed_source)` in
[LibraryWorkspace.jsx](ui/src/LibraryWorkspace.jsx#L261), opens MT source for
review, and leaves the file unsaved. Saving is a separate action through
`/api/library/save` and [save_source](studio_source_editing.py#L173), which
checks the expected disk hash, validates and compiles, creates a backup, and
atomically replaces the file. The duplicate preview does not connect new
rails, change the assembly, or prove a full parametric invariant; the user
should review the formula and any required follow-on construction.

## Page 9 of 10: Reusable-group replacement and visible execution plan

The `ds` workflow is different because it replaces existing line declarations
and their references. `match_line_group` first verifies the template is in the
active project, has one primary output and explicit exposed lines, uses
single-point boundary inputs, and contains an exact `TwoPointLine` group.
It rejects constrained, value-parameterized, transformed, or more complex
templates that its matcher cannot justify
([mt_reuse_match.py](mt_reuse_match.py#L10)). An existing template instance
anchors the provider-member roles. Candidate grouping uses the identities of
the two provider objects, not rail numbers or visual proximity. For each
candidate the matcher returns eight point input bindings, four old-to-new
output references, and every indexed consumer of each old line.

Selecting **Preview plan** invokes
[preview_reuse](mt_reuse_plan.py#L130). It recomputes the match, rewrites an
in-memory source, checks that exactly four unique top-level line declarations
are removed, and checks that source reference counts agree with the indexed
consumers ([mt_reuse_plan.py](mt_reuse_plan.py#L42)). It refuses automated
rewriting of a declaration containing comments, because deleting or moving
that text would be unsafe. It compiles the proposed MT, indexes it completely,
checks that old symbols are gone and the new group exists, and verifies each
consumer now points to the correct exposed group output. It compares the
before/after wireframe not only at defaults but at a bounded set of perturbed
parameter cases ([mt_reuse_plan.py](mt_reuse_plan.py#L113)). That is a useful
regression check, not an exhaustive mathematical proof.

The preview returns an ordered five-step plan: preserve rib providers, create
the group instance, rewire consumers, remove redundant rails, and verify the
model ([mt_reuse_plan.py](mt_reuse_plan.py#L190)). Each step has affected MT
symbols and 3D geometry IDs. The browser plan dock lets the user hover or
focus steps; [LibraryWorkspace.jsx](ui/src/LibraryWorkspace.jsx#L203) passes
`planFocus` to both [ThreeWireframe.jsx](ui/src/ThreeWireframe.jsx) and the
[current MT KG view](ui/src/CurrentMtView.jsx#L54). This is a preview of
intended consequences, not a live edit during hover. The plan also shows the
exact input and output maps.

Applying is explicit. [ChatPanel.jsx](ui/src/ChatPanel.jsx#L184) asks for
confirmation and posts `/api/reuse/apply` with `approved: true` and the
previewed `plan_id`. [apply_reuse](mt_reuse_plan.py#L223) recomputes the
preview under a source lock, rejects any changed plan/hash, requires the
current source to be saved, and uses `save_source` to write the verified text.
It synchronizes the index and returns an undo receipt. Undo is possible only
while that in-memory receipt and backup remain available and the applied file
has not changed ([mt_reuse_plan.py](mt_reuse_plan.py#L244)). This workflow has
a real save/undo operation; the chat skills themselves still do not write.

## Page 10 of 10: Guarantees, tests, limits, and next steps

The strongest present safeguards are structural rather than rhetorical:
project-scoped file paths; saved/draft and source-set hashes; complete-index
and compilation requirements; bounded tool calls; read-only chat skills;
exact candidate maps; in-memory previews; and explicit user approval before
a saved replacement. [ChatService.send](studio_chat.py) verifies the
library and saved source did not change mid-answer. [save_source](studio_source_editing.py#L173)
performs an optimistic disk-hash check, backs up the previous file, and writes
atomically. The UI marks results from earlier source snapshots and disables
preview/apply when a plan has become stale
([ChatPanel.jsx](ui/src/ChatPanel.jsx#L212)).

The tests are also specific. [test_studio_chat.py](tests/test_studio_chat.py)
checks scoped history, draft indexing, backward lookup, bounded graph routing,
rejection of forged paths or tool calls, and the crucial insertion-versus-`ds`
regression. [test_mt_duplicate_plan.py](tests/test_mt_duplicate_plan.py)
checks the inferred `rib7` offset, editable preview, compilation and wireframe
preservation, no file write, and no automatic rails. The reuse tests in
[test_mt_reuse_plan.py](tests/test_mt_reuse_plan.py) cover preview/apply/undo
behavior. The browser flow in [test-repeat-profile.mjs](ui/test-repeat-profile.mjs)
exercises the new instance path. These tests describe observed behavior; they
should be rerun when the method grammar, evaluator, or UI workflow changes.

The main limits are equally important. The intent router uses keywords, not
deep intent understanding. Backward chaining is two levels of type contracts,
not a solved dependency graph. The exact reusable-group matcher handles a
narrow point-to-line construction; it is not a universal MT graph-rewrite
engine. Rectangle offset advancement recognizes a simple arithmetic pattern
in one expression and only for the last instance. The duplicate preview
preserves the existing wireframe at its evaluated values but does not attach
the new profile to rails or an assembly. The visual KG is an exploration view;
its layout is not itself evidence of physical or causal relationships.

For the user's repetitive-modeling goal, the next coherent extension would be
a second, typed **connection plan** after duplication. It should query the
new profile's exposed corner points, identify an existing neighboring rib and
the relevant assembly consumers, propose rail method instances and membership
changes, and display an ordered, hoverable 3D/KG preview. It should then
compile and compare a bounded set of parameter cases before offering an
explicit draft action. That would reuse the present evidence/preview/approval
architecture rather than making the LLM write plausible MT from memory. A
more general planner would also need typed graph unification, cycle detection,
cardinality checks, unit-aware expression validation, and a clear way to ask
the user about ambiguous placement or design intent.

The governing rule is simple: **MT source states what was authored; SQL/KG
facts explain what it means and how it connects; deterministic planners propose
small changes; the compiler/evaluator tests those changes; the user approves
what becomes source.**

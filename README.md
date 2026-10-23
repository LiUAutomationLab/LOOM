# MT Studio

B1 now has a constrained executable geometry slice in
`User Library/GrasshopperBenchmarks/B1VariableThicknessPipe.mt`: explicit class
exports, typed scalar/ordered-list connections, station pairing/sorting, circular
sections, and an Open CASCADE **open ruled shell** with mesh preview. Install
`requirements-geometry.txt` into the Studio environment and run
`.venv/Scripts/python.exe verify_b1.py` for a native BRep and measurement report.
Smooth lofts, solids and numerical Rhino/GH equivalence remain unverified.
Collection stages still include Python-backed wrappers rather than general
MT-authored mapping. The unresolved CircularSections output-marker/composition
issue and immediate correction are recorded in the
[implementation handoff](GRASSHOPPER_IMPLEMENTATION_HANDOFF.md).

Named geometry-output components are available in
`User Library/PortBenchmarks/NamedOutputExample.mt`. The example reuses three
low-level methods, connects public ports independently, and supports source
projection/save/reload. See [build progress](GRASSHOPPER_BUILD_PROGRESS.md) for
the eight-benchmark scope, verification, remaining limitations, and next step.

MT Studio is a file-backed editor for MT models. The Node modeller, MT source
editor, and 3D geometry preview all operate on files in `model_library`.
MT files remain the authoritative model source. Rebuildable SQLite knowledge
indexes support scoped inspection and read-only construction matching. No AI
service is required for these tools.

## Library

The GUI and Windows folder hierarchy use the same two roots:

```text
model_library/
  Standard Library/
    Geometry/
    Engineering/
    Analysis/
    Optimization/
    Production/
  User Library/
    Examples/
    aircraft/
    house/
    <NewProject>/
      <ProjectModel>.mt
      library/
        <ReusableGroup>.mt
```

Learning examples live in the `Examples` user project. Their namespaces begin
with `Examples`, such as `Examples.Engineering.Aircraft.Aircraft`.
The shared Standard Library contains reusable definitions only.

## Scoped knowledge tools

The server builds `output/knowledge/standard.db` (four content tables) and
`output/knowledge/user.db` (the same four tables plus a project registry).
On first use, an existing `.sqlite` database is copied to the matching `.db`
file. The old file remains as a backup; new reads and writes use `.db`.
Stop older Studio server processes before starting the updated server so they
cannot continue writing to the legacy files after the copy.
Existing user files are indexed only for `DescriptorReview` and the migrated
`Examples` project. Other existing projects remain excluded. Newly created or
imported projects are registered automatically, as are new project folders
detected after the initial registry is established.

The tables are `mt_class`, `mt_revision`, `mt_element`, and `mt_binding`.
Elements store typed values, units, ranges, ports, cardinalities, construction
references, and readable labels. Bindings store assignments, ordered membership,
and expression dependencies. Foreign keys prevent connections across projects
or source revisions. Standard definition references use explicit scope and
source hashes. The graph is a view of these records, not a separate graph store.

Run these from the repository with Python 3.10+:

```sh
python knowledge_cli.py index
python knowledge_cli.py producers DescriptorReview Line
python knowledge_cli.py graph DescriptorReview 'User Library/DescriptorReview/RibFrameRectangles.mt'
python knowledge_cli.py match DescriptorReview 'User Library/DescriptorReview/RibFrameRectangles.mt' 'User Library/DescriptorReview/library/ds.mt'
```

The matcher finds five explicit four-line rail constructions in the current
model. It returns boundary-input maps, exposed-output maps, consumer references,
source hashes, and evidence. It changes no MT source. It uses construction and
provider/member roles rather than rail names or coincident coordinates.
Constrained, transformed, nested, or value-parameterized templates outside this
first matcher are rejected rather than approximately replaced.

JSON APIs are `GET /api/knowledge/projects`, `GET /api/knowledge/producers?project=...&type=...`,
`GET /api/knowledge/graph?project=...&path=...`,
`GET /api/knowledge/visualization?path=...`,
`GET /api/knowledge/library-map`, and
`POST /api/knowledge/index`, `/api/knowledge/graph`, or `/api/knowledge/match`.
Graph/match POST requests can include `source` for an unsaved draft. Drafts get
their own immutable index revision without changing the saved file or current
saved revision. Match requests specify `project`, `source_path`, and `template_path`.

The knowledge APIs and matcher use a project-scoped catalog/resolver. The
**Knowledge graph** tab beside **MT source** browses both Standard and User
Library files. Its matrix shows resolved class-to-class module references,
including definitions in the same project; an optional network view shows those links as a
graph. Select a class to inspect a focused neighborhood of MT elements and
bindings, filter by kind, section, relationship, and hop depth, or search for a
specific element. The visualization endpoints can show excluded older projects
read-only without adding them to the chat index. Existing manual
editor workflows remain available for those projects. **Chat** lives in the
right dock beside **Product**, so conversations remain visible while changing
modeling tabs; it connects these tools to a read-only LangGraph supervisor.
Applying replacement drafts is a subsequent milestone.

## Project chats

The chat code is split by responsibility: `studio_chat.py` scopes each request,
configures the model and stores conversation history; `studio_chat_agent.py`
runs the bounded LangGraph supervisor; and `studio_chat_skills.py` declares and
executes the read-only library skills. Server routes delegate to the chat
service. The six skills are **Model inspector**, **Method finder**,
**Group matcher**, **Construction check**, **Geometry selection**, and
**Geometry review**. Each method/match request first requires
inspection. The method finder works backwards from an output type to candidate
contracts and one further level of geometry input prerequisites; it does not
claim to produce a complete executable plan.
Successful match reports are generated directly from verified tool data. Boundary
providers and their points stay unchanged; only matched line constructions are
replacement candidates. Consumer names come from the individual output maps.

Create the project virtual environment and install chat dependencies:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python studio_server.py
```

On Windows use `.venv\Scripts\python` instead of `.venv/bin/python`.
The usual UI build must be present in `ui/dist`.

Without model configuration, LangGraph runs deterministic library-tool workflows
for the action buttons and recognizable inspection, method, match and construction requests.
The GUI explicitly labels this mode **Library tools**. Open-ended conversation
requires a configured tool-capable model. Copy `.env.example` to `.env` and set
`MT_CHAT_PROVIDER` (`openai`, `ollama`, or `compatible`) and `MT_CHAT_MODEL`.
OpenAI uses Responses; the compatible/Ollama adapters use Chat Completions.
Provider endpoints and credentials are optional documented settings in that
example file. Credentials stay on the server and are never returned to the GUI.
Configuration is read on each request; refresh the page after changing it to
update the displayed connection status. No model or paid connection is selected
automatically. See the [OpenAI function calling guide](https://developers.openai.com/api/docs/guides/function-calling)
and [LangGraph overview](https://docs.langchain.com/oss/python/langgraph/overview).

For a local Ollama setup, choose a tool-capable model installed on this machine
(for example `qwen3:8b`) in the ignored `.env`. The supervisor uses Ollama's
local compatible endpoint, bounded replies, and non-thinking mode for
interactive tool calls. It sends no requests to OpenAI. On Windows, start the
installed Ollama app or service. If a project-local Ollama runtime and weights
have been placed under ignored `output/ollama/`, they can instead be started in
one terminal with:

```sh
.venv/bin/python studio_chat.py start-ollama
```

Then run `.venv/bin/python studio_server.py` (or
`.venv\Scripts\python.exe studio_server.py` on Windows) in another terminal and open
`http://127.0.0.1:3031`. The Ollama launcher binds to loopback, disables cloud
models, and uses the project model folder. The runtime/weights and `.env` are
machine-local and are not included in Git; other checkouts need their own Ollama
installation and local tool-capable model. A model alias can preserve a larger
context needed for MT facts and tool results, as described in the
[Ollama compatibility documentation](https://docs.ollama.com/api/openai-compatibility#setting-the-local-context-size).

Conversations are saved separately in `output/chat/chat.db`, scoped to both
project and source file. New conversation and conversation selection are in the
Chat panel header. Each turn records source and library hashes. Old results are marked
as earlier snapshots if the current source/library changes. The active editor
draft and selected object's MT symbol accompany each request; no save is required.
Standard definitions can be inspected in the selected enabled project's context.
Existing excluded projects cannot be queried through chat. No skill can edit,
apply replacements, execute code, or access a different user project's data.

To trace a chat request in code, start at `ChatService.send` in `studio_chat.py`.
`studio_chat_agent.py` contains the two LangGraph stages, `studio_chat_construction.py`
resolves method and target names, and `studio_chat_replies.py` turns verified
tool results into user-facing text. Skill contracts and execution live in
`studio_chat_skills.py`. `studio_database.py` handles the one-time
database filename migration.

An ambiguous replacement request uses Geometry selection instead of the
reusable-group matcher. Select existing MT elements in 3D, the node modeller,
or the current-MT knowledge graph, then review the selection in chat. For a
`RectangleProfile2` request, a four-edge loop can be completed from indexed
point/line connections. **Select all loop members** only changes the review
selection. **Preview RectangleProfile2 replacement** then checks an axis-aligned
rectangle, traces parametric point-producer expressions, rewrites only supported
line declarations and assembly members in memory, compiles the result, and
compares the wireframe across editable parameter probes. The staged preview
includes exact MT changes and highlights affected geometry on hover. **Add
verified replacement to MT draft** updates the editor, node modeller, and 3D
preview; the MT file is not saved until the user uses Save. Unsupported shapes
or references must be edited directly in MT source. Geometry review selection
ends when the draft is added or the MT source changes; it can also be ended
manually from the chat header. Ordinary 3D selection remains available without
adding objects to an old chat review.

For the first acceptance example, open `DescriptorReview/RibFrameRectangles`,
open **Chat** in the right dock, choose `ds` (or allow its existing instance to identify it), and
click **Find similar groups**. Five candidate groups / twenty lines appear with
boundary maps, output maps and consumer evidence. Unsupported or ambiguous group
structures produce an explanation rather than an approximate replacement.

The JSON endpoints are `GET /api/chat/status` and `POST /api/chat/context`,
`/api/chat/history`, `/api/chat/message`. Context/message requests include
`project`, `source_path`, optional `source`, `selected_symbol`, `template_path`,
and messages include `message` plus an optional `thread_id`. History without a
thread ID lists conversations for the active project/file. Client-supplied tool
results, system prompts or conversation messages are never trusted as history.

Numbered subfolders inside each domain are shown without their prefixes and are
omitted from MT class names. For example, `Standard Library/Geometry/02Points/PointXYZ.mt`
is still referenced as `Geometry.Points.PointXYZ`. A class in
`User Library/house/Components/RibFrame.mt` is referenced as
`house.Components.RibFrame`.

**New project** creates a unique folder and its `library` subfolder under
`User Library`. **New MT file** and **Import CPACS** create a matching project
folder by default and store the MT file at its root. Their Destination selector
can instead place a file in an existing project. Existing files remain editable in the source editor.
Extracted classes and groups are stored in that project's `library` folder.
User Library MT files can be deleted from the file toolbar or by right-clicking
their tree entry. Deletion requires confirmation and is blocked when another
MT file references the class. Standard Library files cannot be deleted in the UI.
User Library folders can be deleted from their tree menu, including project
folders and their contents. The dialog requires the folder name and lists its
contents; deletion is blocked if an outside MT file references a class inside.
In the 3D view, Ctrl-click multiple objects and right-click to create a
reusable MT group. That action writes a new class file and updates and saves
the originating project MT file without changing its wireframe.

## CPACS Import

**Import CPACS** accepts a local CPACS XML file and writes a new parametric MT
file into a new project by default, or an explicitly selected existing project.
It imports aircraft **wing and fuselage skeletons**:
two points per section (leading and trailing), one chord line per section, and
leading/trailing connectors for wing segments. It reads airfoil x coordinates
only to determine chord extent. The resulting MT contains only point and line
methods, one local frame, and editable parameters for wing offsets, section
offsets, chord lengths, positioning distances, sweep angles, dihedral angles,
and nonzero wing, section, and element rotation angles. Wing section placement
and chord directions compose those transforms in CPACS order. Highly stacked
multi-axis rotations may exceed the MT expression complexity limit.
For fuselages it creates section center and top/bottom/left/right points, section
connectors, and longitudinal rails. Section positions and profile scales are
editable MT parameters. Standard superellipses and rectangles contribute their
cardinal points; for a point-list profile the cardinal extrema are used.
The preview shows the authored side, without mirroring symmetry.

This is a deliberately limited wireframe translator, not a full CPACS geometry
implementation. Nacelles, rotors, control surfaces, full profile curves,
surfaces, solids, and internal structure are omitted. Rotated fuselage and
nonidentity parent transformations, and negative scales, are rejected rather
than silently approximated. Only `absLocal` translations are supported. A wing needs airfoil `pointList/x` data; positioning
references must point to earlier sections. Imported source XML is not stored; the generated MT
file is the editable project artifact. The positioning vector follows the
[CPACS positioning definition](https://www.cpacs.de/documentation/CPACS_3_4_0_Docs/html/078d005d-1551-0839-b03a-0677c404a45a.htm).

## Run

Python 3.10+ and Node.js are needed. The Python backend requires no pip
packages.

```powershell
Push-Location .\ui
npm ci
npm run build
Pop-Location
.\start-studio.ps1
```

Open http://127.0.0.1:3031/. Source and node edits share an in-memory undo/redo
session. Saving writes the MT file and preserves a backup; reloading begins a
new undo/redo session.

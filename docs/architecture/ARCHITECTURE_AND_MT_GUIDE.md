# MT Studio: architecture and MT modeling guide

This document describes the **MT-only copy in this repository**, not the older,
larger CadAgent application from which some modules and library files came. It
starts with the whole system, then follows an `.mt` file through parsing,
editing, validation, evaluation, and saving. The last section describes the core
language and editing modules; it is not a full file list.

The Standard Library has since been migrated in full to the shared structure;
see the language contract and, for how it got
there, the single-body migration report,
collection components and the
earlier common-language audit (all history).
Legacy geometry-body examples in section 2b are compatibility syntax; section 2 is
the current authoring form, and its examples are checked by a test.

Collections and Geometry use one `algorithm` body: `module Class name;` declarations,
bindings, expressions and ordered control flow. Backend invocation is
`algorithm { operation name; }` (with `arguments { }` only for ports that differ).
`Collections.Maps.Map<T, R>` calls a Method once per item in an MT `for each` loop;
the older `LegacyMap` / `Count` calls specialise to typed recipe methods
(`studio_collection_editing.py`).

## 1. The system in one picture

```text
model_library/**/*.mt                  authoritative, durable model source
        |
        +--> studio_library.py          inventory and safe file access
        +--> kg2_methods.py             derived method catalog (in memory)
        +--> mt_descriptor.py           parse native object/method declarations
                  |
                  v
            mt_descriptor_compile.py   architecture + geometry + recipe
                  |                            |             |
                  |                            |             +--> recipe_contract.py
                  |                            +--> kg1_contract.py
                  +--> point_line_evaluator.py --> solids, surfaces, points, lines (Open CASCADE)
                                |
                                v
studio_library_workspace.py            temporary workspace for one MT file
        |
studio_source_editing.py               source/node projection and guarded save
        |
studio_server.py <--- HTTP/JSON ---> React UI in ui/src
        |
        +--> mt_model_source.py         regenerate supported MT declarations
        +--> mt_class_extraction.py     turn selected nodes into a new MT class
```

Building solids: `mtstudio/kernel` (Open CASCADE); agents and chat: `mtstudio/harness`, `mtstudio/studio/chat/`
(see AGENTIC_PIPELINE_GUIDE.md).

MT files are the authoritative model store. SQLite indexes are derived; bounded
native geometry operations call Open CASCADE through the evaluator. `studio_server.py`
serves the built React UI and exposes a JSON API. The `.mt` files are the
saved model. Catalogs, architecture dictionaries, geometry dictionaries,
recipes, layout maps, and wireframes are derived or temporary working data.
Some internal dictionary fields still say `kg1` or `kg2` because they were
retained from the original codebase. The scoped knowledge tools now add a derived
SQLite index through `mt_knowledge.py` and `mt_index_extract.py`; `mt_reuse_match.py`
uses those records for read-only exact line-group matching. There is no RDF store,
separate graph database, general semantic reasoner, or independent saved recipe.
Standard definitions and each enabled user project are isolated; refer to the
root README for the knowledge API and CLI. The example classes that lived under
`User Library/Examples` were removed; they are kept only as test fixtures in
`tests/fixtures/removed_models`.

### The four important in-memory representations

| Representation | What it means | Built by / used by |
| --- | --- | --- |
| `catalog` | Available MT method definitions: signatures, operations, types, source paths, and parse problems. | `kg2_methods.compile_catalog`; compiler, recipe validator, and UI. |
| `architecture` | A product, functions, components, and physical relationships. A geometry-only class gets a minimal preview architecture. | `Compiler.architecture`; geometry validation and source export. |
| `geometry` | Typed geometric objects, frames, relations, parameters, provenance, and optionally a wireframe. It is a fact/topology model, not necessarily evaluated CAD geometry. | `Compiler.geometry`; contract validation, UI, evaluator. |
| `recipe` | Explicit method instances that produce objects, plus their input-object connections, value expressions, parameter bindings, and composite groups. | `Compiler.recipe` or `seed_recipe`; editor, evaluator, source export. |

The *method definition* in the catalog is different from a *method instance* in
a recipe. `Geometry.Points.PointXYZ` is a reusable class definition. A recipe
instance such as `startPointM` selects that definition, binds its `x/y/z` values,
and names the particular point it produces. `validate_recipe` checks the
selection and connections; it does not invent, rank, or choose methods.

## 2. Writing an MT file

This section is the current authoring form. Every complete ```` ```mt ```` example in
`docs/architecture` is parsed by `tests/test_doc_examples.py`, so an example here that stops
matching the language fails a test. Older forms (`collections`, `components`, `expressions`,
`primitive`, `compute`, split `geometryObjects`/`geometryMethods`) are rewritten into the current
form when a file is read (`mt_upgrade.py`, see [MT_GRAMMAR.md](MT_GRAMMAR.md)); no library file
uses them, and new files must not. The object-form `geometry` block of section 2b is still read.

An MT file declares one class, `MT ClassName { ... }`, and the file name matches the class
name. The folder path gives the namespace: `Standard Library/Geometry/02Points/PointXYZ.mt` is
`Geometry.Points.PointXYZ` (the two-digit folder prefixes only order the folders).

A file has these sections, in this order:

| Section | What it holds |
| --- | --- |
| `descriptor` | Metadata: `version`, `usage` (`Instance` for a model, `Template` for a reusable class), `role` (`Part`, `Assembly`, `Document`, `Declaration`, `Interface`; see MT_GRAMMAR.md), `implementation Primitive` for a class that calls a kernel operation. |
| `naturalLanguage` | `summary "..."`, `useWhen "..."` (when to pick this class) and optional aliases and concepts: text for people, search and agents, never executed. |
| `methodSignature` | The public contract. `values configuration;` makes every parameter an input; `output Type name source algorithm.instance.port;` names each public result. |
| `configuration` | `parameter Type name domain [low, high] default value;`, or `required` / `optional` for an input that has no default. |
| `algorithm` | The construction: module instances, their bindings, `let` values, `check`s and loops. |

### A complete model

```mt
MT HoledPlate {
  descriptor { version "1.0"; usage Instance; }
  naturalLanguage { summary "A rectangular steel plate with one round hole through its middle."; }
  methodSignature {
    values configuration;
    output Solid plate source algorithm.steel.solid;
  }
  configuration {
    parameter Length width domain [10 mm, 1000 mm] default 120 mm;
    parameter Length depth domain [10 mm, 1000 mm] default 80 mm;
    parameter Length thickness domain [1 mm, 50 mm] default 6 mm;
    parameter Length holeRadius domain [1 mm, 30 mm] default 8 mm;
  }
  algorithm {
    // the blank: a box on the origin
    module Geometry.Points.PointXYZ origin;
    module Geometry.Solids.Box blank;
    blank.corner = origin.point;
    blank.sizeX = inputs.width;
    blank.sizeY = inputs.depth;
    blank.sizeZ = inputs.thickness;

    // the hole: a cylinder on a vertical axis through the middle, taken away from the blank
    let Length midX = inputs.width / 2;
    let Length midY = inputs.depth / 2;
    module Geometry.Points.PointXYZ holeBottom;
    holeBottom.x = midX;
    holeBottom.y = midY;
    holeBottom.z = 0 mm - 1 mm;
    module Geometry.Points.PointXYZ holeTop;
    holeTop.x = midX;
    holeTop.y = midY;
    holeTop.z = inputs.thickness + 1 mm;
    module Geometry.Curves.TwoPointLine holeAxis;
    holeAxis.startPoint = holeBottom.point;
    holeAxis.endPoint = holeTop.point;
    module Geometry.Solids.Cylinder hole;
    hole.axis = holeAxis.line;
    hole.radius = inputs.holeRadius;
    module Geometry.Boolean.BooleanDifference drilled;
    drilled.target = blank.solid;
    drilled.tool = hole.solid;

    module Geometry.Operations.AssignMaterial steel;
    steel.solid = drilled.solid;
    steel.material = "Steel";
  }
}
```

It builds one 56,394 mm³ steel solid (120 × 80 × 6 mm less the 8 mm hole).

### The rules the example follows

- **One statement per line.** `module Class name;` declares an instance; `name.port = expression;`
  binds one of its inputs. An unbound input takes the class's default (`origin` is at 0, 0, 0).
- **Inputs are read as `inputs.name`**, other instances' results as `instance.port`
  (`blank.solid`), and a `let` by its name. The order of statements does not matter: the algorithm
  is ordered by what depends on what.
- **Every length and angle has a unit** (`m`, `mm`, `cm`, `in`, `ft`, `deg`, `rad`). A bare number
  is a plain number: `w + 5` is refused, `w + 5 mm` and `2 * w` are fine, `w / 1 mm` is a plain
  number. The one arithmetic is `mtstudio/language/mt_compute.py`; the editor's value hints follow
  the same table (`tests/fixtures/mt_arithmetic_cases.json`).
- **Types are checked when a value is bound**: a `Real` cannot bind to a `Length` input, a `Line` to a
  `Point` input. Parameters outside their `domain` are refused with the value and the limit.
- **Names** are `[A-Za-z_]` followed by letters, digits and `_`, camelCase for instances, ports and
  parameters, PascalCase for classes. Generators make names with `mtstudio/language/mt_names.py`.
- **Errors give the file's line and column** (`Line 24: Expected ';', found 'module' (column 5)`);
  build errors give `path:line:`.

### Shorter forms

A module's inputs may be bound in the call, and a point written as three lengths with one unit. These lines
mean exactly the same as the longer form above and may be mixed with it:

```
module Geometry.Solids.Box blank(corner: [0, 0, 0] mm, sizeX: inputs.width, sizeY: inputs.depth, sizeZ: inputs.thickness);
module Geometry.Solids.Cylinder hole(axis: holeAxis.line, radius: inputs.holeRadius);
```

Write one or the other for a given input, not both (a second binding of the same input is refused).

### A reusable class

A class other files call has `usage Template`. A *composite* has an `algorithm` like the model
above. A *primitive* calls one kernel operation. With `operation name;` alone, every input goes to the
operation's port of the same name; write an `arguments { port = expression; }` block only for a port that is
named or computed differently. The Slot primitive (abridged) needs no block:

```mt
MT Slot {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal slot cut through a sheet at a point."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter Point at required;
    parameter Length slotLength domain [0.1 mm, 10000 mm] default 20 mm;
    parameter Length slotWidth domain [0.1 mm, 10000 mm] default 4 mm;
  }
  algorithm {
    operation sheetSlot;
  }
}
```

Documents (`role Document`), sketches and drawings are MT files too, each with its own section
grammar: see [MT_DOCUMENT_GRAMMAR.md](MT_DOCUMENT_GRAMMAR.md), [MT_SKETCH_LANGUAGE.md](MT_SKETCH_LANGUAGE.md)
and MT_DRAWINGS.md. Declarations (`role Declaration`) describe engineering
contracts that are indexed but never built; their parameters may use any engineering unit (`kg`, `N`).

## 2b. The older geometry model (compatibility)

The rest of this section describes the geometry-object compiler that the older forms use.

### Type, unit, frame, and identity rules

- MT signature types such as `Point` or `Line3D` are mapped to the internal
  geometry types used for recipe compatibility. Each method output must match
  its target object's type, and each input port enforces its type and maximum
  cardinality. Complete compilation also requires minimum cardinalities.
- The parser builds expression trees for numbers with units, references, lists,
  arithmetic, indexing, and a restricted set of calls. The compiler checks
  dimensions and parameter bounds; preview values are converted to meters and
  radians. The evaluator does not run arbitrary Python from an MT expression.
- Each `.mt` file declares one local `CoordinateFrame`. Additional authored
  placements are not supported; constructed geometry receives position through
  library method inputs. Imported geometry can reference the shared frame and
  point anchors. Identity frames in imported geometry-only modules are folded
  into the caller's local frame; transformed imported frames require an
  explicit method-based migration.
- `Provided` versus `Derived`, and `Resolved` versus `Placeholder`, distinguish
  authored facts from targets or results. The geometry contract uses relations
  such as `OrderedMember`, `StartPoint`, `EndPoint`, and `BoundedBy` to represent
  topology even when no drawable point/line result exists.
- Parameter edits in the 3D workspace patch configuration defaults in the MT
  source. They do not rewrite commented geometry declarations; the same
  updated source drives subsequent preview evaluations and can be saved.
- Source symbols and canonical internal IDs are distinct. Annotation
  `identities`, when present, helps restore stable editor IDs after source is
  parsed or regenerated; diagram `place` entries restore node positions.

### Planes, sketch axes and extrude directions

A `Plane` value is an origin and a unit normal. The normal is the way a
positive extrude, cut or `OffsetPlane` distance goes. A sketch on a plane uses
two in-plane axes, u (sketch x) and v (sketch y), worked out from the normal
alone (`plane_basis` in `mtstudio/kernel/sketch.py`): u is the world Z axis
crossed with the normal, made unit length, so u is always level; when the
normal points straight up or down, u is +X. Then v = normal x u.

| Plane | Normal | u (sketch x) | v (sketch y) |
| --- | --- | --- | --- |
| `StandardPlane` XY (top) | +Z | +X | +Y |
| `StandardPlane` XZ (front) | -Y (toward the viewer) | +X | +Z |
| `StandardPlane` YZ (right) | +X | +Y | +Z |
| `OffsetPlane` | the base plane's | the base plane's | the base plane's |
| `AnglePlane` | tilted about U or V (right-hand rule) | Z x normal | normal x u |
| `PlaneFromFace` | the face's outward normal (`flip` turns it inward) | Z x normal | normal x u |

So on the front plane XZ a positive extrude grows toward -Y and an
`OffsetPlane` of +20 mm from XZ sits at Y = -20 mm. Use `reverse = true` on
`ExtrudeClosedProfile`, `ExtrudeCut`, `ExtrudeUpToNext` or `CutUpToNext` (or a
negative distance) to go the other way. For `AnglePlane`, when the hinge axis
is level u lies along the hinge (its sign is the one that keeps u = Z x
normal, so it can flip with the sign of the angle); when the hinge is vertical
v stays +Z and u turns with the plane. `PlaneFromFace` puts its origin at the
model origin projected onto the face, so sketch coordinates on a level face
read like world X and Y (`origin "picked point"` puts it at the picked point
instead, and `offset` moves the plane along its normal); in the UI, Sketch >
New sketch > Pick a face writes it with the clicked point.

A cut feature (`ExtrudeCut`, `ExtrudeCutThroughAll`, `CutToFace`,
`CutUpToNext`, `RevolveCut`) that splits the part keeps every piece as one
multi-body solid; its volume is the sum of the bodies, and a later
`BooleanUnion` whose tool bridges the pieces joins them into one solid.
`BooleanDifference` refuses a split unless `bodies = "keep all"`.

## 3. What happens in a normal UI session

### Open and inspect a class

1. `studio.ps1 start` runs `studio_server.py` after the UI has been built.
   `GET /api/library` invokes `library_inventory`, which walks `.mt` files and
   returns display entries (including parse errors rather than hiding a file).
2. Selecting a file calls `GET /api/library/workspace?path=...`.
   `source_path` confines the request to an existing `.mt` inside the library;
   `library_source` reads the actual text and computes its hash.
3. `library_workspace` compiles an in-memory catalog, extracts parameters, and
   takes one of three paths: (a) parse and compile native `geometry`
   declarations; (b) construct a method template from a signature; or (c)
   recognize explicitly connected legacy geometry modules. If none produces a
   model, it returns a **definition-only** workspace with modules and
   parameters for inspection, not invented 3D geometry.
4. `authored_workspace` adds source locations, stable-ID remapping, diagram
   positions, and a reason when node rewriting is unsafe. The response gives
   the UI the source, catalog, geometry, recipe, architecture, warnings, and
   layout together. The browser holds its current editing state in memory.

### Edit, preview, and save

- In Source view, `useModelEditing.js` debounces the text and calls
  `POST /api/library/edit`. The server parses/compiles the supplied text as an
  override without writing it. Invalid or unsupported source is reported to
  the UI. The source buffer stays the prospective source of truth.
- In Node or Configure view, the browser changes its temporary geometry,
  recipe, or positions. It calls `POST /api/library/project`; `project_source`
  patches parameter defaults, regenerates supported native geometry sections
  through `model_source` when recipe edits require it, retains selected opaque
  declarations, updates identity/layout annotations, and parses the result
  again. Files with comments or declarations the generator cannot preserve
  are node-read-only for geometry edits; Source view remains available.
- The 3D panel calls `POST /api/library/evaluate` with the current source and
  working recipe/geometry. `validate_component_geometry` and `validate_recipe`
  check the request; a model already built comes from the build cache.
  `evaluate_point_line_recipe` (the name is historical) builds the solids,
  surfaces, points and lines in the Open CASCADE kernel and returns them with
  measurements and warnings; evaluation never writes an `.mt` file.
- `POST /api/library/save` compares the hash supplied when the file was opened
  with the **current disk file**. If another writer changed it, save is
  rejected. Otherwise it validates the proposed source/catalog, copies the
  old file to `output/backups`, writes a temporary file in the same directory,
  flushes it, and atomically replaces the `.mt` file. The response is a fresh
  workspace and hash. `output/` is ignored by Git.

### Reuse or extract a class

- Selecting an authored `compositePointLine` method can call
  `POST /api/model/expand-composite`. `mt_composite_recipe` makes a temporary
  MT descriptor, compiles the authored composite into its child objects and
  methods, remaps identities, and inserts that group into the unsaved recipe.
- `POST /api/library/classes/extract` takes selected recipe nodes, follows
  their producing-method and composite dependencies, turns external inputs
  into typed input ports, writes a new local MT class, replaces the selection
  with a reusable composite instance in the caller, and checks the wireframe
  is unchanged. `studio_server.extract_and_save` then saves the new class and
  caller under a lock, removing the new class on the supported failure path.
  This is coordinated file work with rollback checks, not a database
  transaction.
- `POST /api/library/group` uses the same extraction transaction for a 3D
  multi-selection in a User Library project. It writes the reusable class to
  `<project>/library/<GroupName>.mt` and saves the updated caller MT at the
  project root. Existing local assemblies remain in the caller.
- `POST /api/library/create` validates a new MT class and creates its file
  only if the path is free; it deletes that new file if workspace validation
  fails. All three write paths are confined to `model_library`.

### Nodes, source and indexing

The node modeller is a projection of the MT declarations. Bindings create
wires; scripted expressions remain inspectable/editable source and dependency
paths. Loop/branch boundaries remain labelled language constructs rather than
invented MT library classes. Algorithms accept forward typed connections and
reject cycles. Node dragging writes MT diagram annotations. There is no second
canvas model.

The wire rules live in one place, `mtstudio/language/mt_graph_connect.py`:

- `port_rules()` is the type data (aliases, Integer/Ratio widening, subtypes such
  as Port→Point, recipe geometry-slot compatibility). It travels with every
  workspace as `port_rules`; the browser (`ui/src/portRules.js`) only holds it,
  to light up sockets that fit while a wire is dragged.
- `check_connection` decides a finished wire and returns the MT binding edit, or
  a plain reason it was refused (type, static input, loop, source order).
  `POST /api/library/connect` applies it; `check_only` returns just the verdict.
- `add_node` (`POST /api/library/graph/add`) inserts a module at the end of the
  open section or loop body with its declared defaults, optionally wired from the
  output a wire was dropped from, and refuses when required inputs would stay
  empty.

`GET /api/library/graph?path=` returns the body graph from the declarations alone
(about a second for the bicycle, against a full build), so the Nodes view shows
the graph while the model builds. Layout (`ui/src/graphLayout.js`) is derived:
columns by dependency, a tall column wrapped, modules sharing a first name word
grouped; positions saved in the diagram annotation still win, and Arrange saves
the automatic layout as the file's own.

The knowledge graph does not redraw a file's internals: that is the Nodes view.
Choosing a file there shows its place in the library (`ui/src/fileNeighbourhood.js`,
built from the library map's use links): the files it uses, the files that use it,
and the top-level models it ends up in. A click moves to another file; a
double-click or Open in Nodes opens it where its internals are.

```text
saved .mt -> parser/catalogue -> typed dependency + procedure plan -> evaluator
    |                                      |                         |
    +-> rebuildable SQLite/KG              +-> source-backed graph   +-> 3D

node/configure/source edit -> unsaved MT draft -> same parse/plan/evaluate path
                                |
                                +-> Save -> .mt -> reparse on reopen
```

Binding edits patch their actual algorithm source spans. Optional bindings are
inserted into the same region. Local index references resolve to the lexical loop
item or declared module. Saved and draft paths share the parser/evaluator;
source offsets retain their actual newline/comment widths.
`mt_algorithm.finish_algorithm` attaches bindings to their lexical declarations and
`ordered_algorithm` plans the module calls and ordered procedure barriers;
`mt_dataflow.ordered_body` routes algorithm bodies to that planner, and
`mt_compute.ComputeRuntime` interprets the resulting statements.

## 4. Python files, one by one

The files below are grouped by responsibility, not alphabetically. Function
names in backticks are useful search points when following a request.

### HTTP, library, and workspace orchestration

#### `studio_server.py`

The HTTP entry point. `main` selects host/port, static UI directory, and
library root, then starts `ThreadingHTTPServer`. `StudioHandler` serves the
built UI and routes the library/workspace/edit/project/save/evaluate/create/
group/extract/composite API requests, among many others (chat, harness, documents,
MCP at `/mcp`, imports, ...); the default port is 3031. JSON responses disable caching; request
bodies are capped (2 MB by default, larger for chat messages, imports, attachments and images:
`read_json`) and non-finite JSON constants are rejected. Its
`create_file` checks the path and class identity, writes with exclusive-create,
and validates the new workspace; `extract_and_save` coordinates both files.
`create_project` makes a unique project folder with an empty `library`
subfolder, and `create_reusable_group` places 3D-created groups there.
The process has no model store beyond the `.mt` files and in-memory requests.

#### `studio_library.py`

Owns safe source access and the library inventory. `source_path` rejects
absolute, escaping, nonexistent, or non-MT paths. `_entry` parses one MT file,
derives its namespace/kind/summary/parameters and descriptor counts, and
surfaces a parse failure as an `Unparsed` entry. `library_inventory` scans the
library; `library_source` returns the exact text, entry, and SHA-256 hash.
Inventory classification is for browsing; it is not the method catalog.

#### `studio_library_workspace.py`

Builds a disposable editing/preview workspace for one file.
`library_workspace` accepts an unsaved source override, rebuilds the derived
catalog with that override, checks numeric defaults, resolves native nested
descriptor modules, and compiles supported geometry. For a signature-only
method it creates placeholder input/output objects and a seeded recipe; for
explicitly connected older syntax `_legacy_geometry` lowers the connections;
otherwise it preserves a definition-only view. `_bind_defaults` connects
configuration parameters to value ports. `evaluate_library_workspace`
validates the request and returns the built results (from the build cache when
the model is already built) or warnings.
Nothing in this module saves a recipe or a product file.

#### `studio_source_editing.py`

Owns the source-backed editing boundary. `authored_workspace` adds stable
identities, source locations, and diagram positions to `library_workspace`.
`_check_geometry_rewrite` blocks node edits that would discard comments or
unsupported geometry declarations. `project_source` turns supported model
edits back into MT source while preserving the rest of the authored document
where it can. `save_source` locks writes, checks the original content hash,
validates source and catalog, makes a backup, and replaces the file using a
temporary file. `SOURCE_LOCK` also coordinates create/extract calls in the
server; it protects this process's writes, not edits made by other processes.

### MT text, parsing, compilation, and generation

#### `mt_source_document.py`

Low-level source-preserving utilities. `mask` hides comments and strings
without moving character offsets; `closing`, `sections`, and `statements`
locate balanced blocks and statements. `geometry_program` combines relevant
geometry bodies for catalog scanning. `migrate_source` merges older
`geometryObjects` and `geometryMethods` blocks into one `geometry` block,
preserving comments and strings; `migrate_library` applies that conversion
to library files. `migrate_local_frame` adds a missing local frame but rejects
multiple frames for manual method-input migration; `require_local_frame` guards authored
saves and new files. `read_source` keeps newline bytes as
text, `content_hash` hashes that text, and `replace_section`/
`patch_parameters` edit targeted portions. `identity_block` serializes stable
editor IDs into MT annotation text.

#### `kg2_methods.py`

Despite its legacy name, this is a **passive MT method catalog builder**.
`parse_mt` removes comments, reads class/summary/aliases/concepts,
configuration rows, an explicit `methodSignature`, geometry interface
requirements, outputs, and operations. It maps MT output types to internal
geometry types and marks example methods nonselectable. For
`compositePointLine`, it also parses the class's authored implementation.
`compile_catalog` scans sorted `.mt` files into `templates`, `methods`,
`problems`, and a catalog hash. Normal files use a process-local LRU parse
cache keyed by path, modification time, and size; unsaved source overrides
bypass it. It neither stores SQL rows nor performs graph inference.

#### `mt_descriptor.py`

The native MT geometry parser. `Parser` tokenizes the supported syntax and
builds expression trees for numeric/unit literals, strings, references,
arithmetic, lists, calls, and indexing. `parse` records descriptor metadata,
parameters, engineering declarations, frames, objects, relationships,
geometry-method modules/realizations/bindings, and constraints. It checks
duplicate symbols, nesting, and basic syntax, while ignoring unrelated
top-level sections. `parse_descriptor` is the entry point. `load_descriptor`
resolves geometry-only library modules by qualified path, prefixes their
symbols into the caller, rejects missing/ambiguous references, cycles, and
excessive nesting. Parsing is not the same as evaluating geometry.

#### `mt_descriptor_compile.py`

The main semantic lowering step. `compile_descriptor` first expands authored
composites, then `Compiler` validates conventions, parameter types/domains,
units, canonical IDs, references, and bindings. `architecture` creates the
physical structure and checks it with `kg1_contract`. `geometry` converts
source objects, frames, membership/endpoints, symmetry, and parameter
dependencies to typed facts. `recipe` resolves each method class against the
catalog, binds value/object ports, enforces one producing method per target,
and validates the explicit dependency graph. The function then evaluates its
supported point/line subset, enriches derived facts with results, validates
component geometry, and returns architecture, geometry, recipe, wireframe,
metadata, and warnings. `allow_unresolved=True` permits a preview workspace
with unresolved inputs instead of pretending they were computed.

#### `mt_model_source.py`

The reverse direction: `model_source` serializes an architecture, geometry,
and recipe into native MT text. It emits configuration, engineering,
geometry objects, the local frame, facts, and method instances with qualified class
references and port bindings. `model_symbols` maps internal IDs back to MT
symbols, including composite member names; expression formatting keeps
parameter and composite-input references meaningful. Unchanged composite
internals can be hidden behind the reusable class instance, while explicit
overrides remain visible. This generator is for the supported subset; the
source editor surrounds it with preservation guards before replacing authored
sections.

#### `mt_diagram_annotations.py`

Reads and patches `annotation.diagram.place` positions. `diagram_positions`
extracts coordinates, `workspace_positions` maps source symbols to editor IDs,
and `patch_diagram` validates bounded finite positions and updates only the
diagram part of the annotation. `only_diagram_changed` can compare two MT
texts while disregarding diagram differences. Layout is stored in the `.mt`
file so it survives reload without a separate layout database.

#### `studio_model_editing.py`

Connects parsed source to editor identity. `source_map` tokenizes declarations
and records source offsets/lines for objects, frames, and parameters so UI
selection can locate authored text. `_remap` replaces generated IDs with IDs
recorded in source annotations across nested geometry/recipe dictionaries;
`_remap_expression` uses Python's AST to rename identifiers inside restricted
expression strings rather than blindly replacing substrings.

#### `mt_expressions.py`

`simplify_expression` conservatively folds literal arithmetic and neutral
terms using a Python AST, then formats the result. It avoids transformations
that could change an unknown unit dimension, such as removing a potentially
meaningful multiplication by one. It is a formatter/simplifier, not the
evaluator and not an unrestricted execution path.

### Geometry contracts, recipes, evaluation, and reuse

#### `kg1_contract.py`

Another retained name, this time for **Python dictionary contracts**.
`normalize_architecture` and `validate_architecture` check product/component/
function identities, hierarchy, quantities, references, and physical
relationships. `normalize_component_geometry` canonicalizes IDs and fills
defaults for objects, parameters, relations, bindings, and frames.
`validate_component_geometry` chooses the `FinalTargets` or `SourceTopology`
rules; its validators check supported geometry types, provenance, topology,
connectedness where required, parameter units/defaults, and measurement
binding roles. These are direct procedural checks, not SHACL or a KG server.

#### `recipe_parameter_binding.py`

`normalize_recipe` deep-copies a recipe, supplies coordinate-frame and
binding-policy defaults, lifts the geometry's parameters into it, and migrates
several older input-port names. `_refresh_parameter_statuses` marks parameters
Bound/Unbound from explicit value bindings and updates unresolved IDs. This
normalization keeps old recipe shapes usable without selecting new methods.

#### `recipe_contract.py`

`seed_recipe` makes goal/existing recipe objects from geometry with **no
automatic method choices**. `validate_recipe` checks IDs, the coordinate
frame, method availability and signatures, output types, object-input types
and cardinalities, single producers, value-port bindings, parameter status,
and cyclic method dependencies. In `complete=True` mode it also requires
missing mandatory inputs and required outputs to be produced. Preview editing
can use the less strict mode while the graph is still being assembled.

#### `point_line_evaluator.py`

The model evaluator. `parameter_quantities` applies overrides,
ranges, editability, and unit conversion. `evaluate_expression` walks a
restricted Python AST for arithmetic, trigonometry, coordinates, anchors,
composite inputs, and plane helpers while enforcing dimensions and complexity
limits. `evaluate_point_line_recipe` (the name is historical) resolves the recipe
through `mt_value_evaluator` and builds solids, surfaces, points and lines in the
Open CASCADE kernel (`kernel/geometry_kernel.py`); meshes are made only for the
shown solids. It returns them with measurements, effective parameter values and
warnings. It never writes the .mt source.

#### `mt_composites.py`

`expand_composites` copies a parsed descriptor and inlines an authored
`compositePointLine` method's objects, frames, child realizations, bindings,
parameter checks, and exposed ports under qualified internal names. It
borrows connected input objects, retains the containing output, detects
cycles/nesting limits and collisions, and records group membership so the
recipe can still treat the result as one reusable class. `method_class`
requires an unambiguous catalog match for a qualified method class.

#### `mt_composite_recipe.py`

`instantiate_composite` is the editor-side expansion path for one selected
recipe instance. It creates a temporary source fragment for that instance,
parses/compiles it through the normal pipeline, remaps child IDs under the
existing instance, replaces any prior expansion of that output, and validates
the combined unsaved recipe. Unrelated recipe methods stay in place.

#### `mt_class_extraction.py`

`extract_class` turns selected object/method nodes into a reusable
`compositePointLine` MT class. It includes selected producers and composite
internals, finds external object inputs and used parameters, builds a class
signature with named output ports, and validates the generated class against
the catalog. It then constructs a parent composite instance in the caller's
temporary recipe, compares before/after wireframes, and returns proposed
source plus caller geometry/recipe. This function itself does not write the
files; `studio_server.extract_and_save` performs the coordinated save.
For User Library projects, the class path defaults to the project's `library`
subfolder; Standard Library extraction retains its originating directory.

### Test Python files

`tests/__init__.py` only marks the test package and contains no tests.

| File | What it exercises |
| --- | --- |
| `tests/test_studio_library.py` | Inventory/source metadata, read-only behavior, path confinement, and HTTP inventory/source endpoints. |
| `tests/test_studio_library_workspace.py` | Opening the present library without writes, method templates, parameter units/defaults, legacy connected modules, definition-only fallback, invalid preview input, and workspace HTTP evaluation. |
| `tests/test_mt_descriptor.py` | Native parsing/compilation, frames, units, profile sharing, point/line realization, bad bindings/cycles, method operation dispatch, and MT source round trips. |
| `tests/test_mt_composites.py` | Authored composite geometry, parameter/plane/frame behavior, nesting, source export, invalid constraints, and recipe instantiation. |
| `tests/test_recipe_contract.py` | Manual recipe seeding, valid typed method connections, and duplicate value-binding rejection. |
| `tests/test_mt_diagram_annotations.py` | Diagram preservation, invalid coordinates, source projection, and extracted-class positions. |
| `tests/test_mt_source_authoring.py` | Source/parameter editing, guarded node projection, save validation, catalog-cache invalidation, class extraction, and caller/class round trips. |
| `tests/test_mt_only_server.py` | End-to-end API workspace/evaluation/save/create/extraction behavior, rollback, and absence of old AI/database endpoints. |

The UI also has JavaScript tests in `ui/test-*.mjs`; those are not Python files
but cover tree, geometry-selection, extraction-layout, editing workflows, and
ThreeSectionWing parameter/source synchronization.

## 5. Boundaries worth remembering

- The `.mt` source is durable; catalog, recipe, architecture, and wireframe
  are not independently persisted here. `output/backups` contains old MT
  copies after saves, not a model database.
- `model_library/README.md` describes the same file-backed library roots and
  project-local reusable class folder used by this runtime.
- A syntactically readable MT class is not automatically previewable. Native
  compilation can fail; legacy classes may be definition-only; methods whose
  operations are outside the point/line subset may be described but not drawn.
- A node edit and a source edit reach the same saved MT file through different
  routes. When preserving an authored declaration is uncertain, the node
  projection is blocked and direct Source editing is the intended path.
- Content hashes prevent silent overwrites from outside edits. They do not
  provide multi-user merge, transactions across arbitrary files, or versioned
  history beyond Git and the local save backups.

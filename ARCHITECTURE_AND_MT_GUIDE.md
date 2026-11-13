# MT Studio: architecture and MT modeling guide

This document describes the **MT-only copy in this repository**, not the older,
larger CadAgent application from which some modules and library files came. It
starts with the whole system, then follows an `.mt` file through parsing,
editing, validation, evaluation, and saving. The last section accounts for every
Python file, including the tests.

The Standard Library has since been migrated in full to the shared structure;
see [the current single-body implementation](MT_UNIFIED_ALGORITHM.md) and
[language contract](MT_LIBRARY_STRUCTURE_CONTRACT.md). Legacy geometry-body
examples later in this guide remain compatibility syntax used by existing
User Library projects. They are not the current Standard Library layout.

The current B1 extension adds explicit public exports, typed scalar/ordered-list
ports, and `mt_value_evaluator.py` alongside the legacy geometry evaluator.
`geometry_backend.py` constructs and tessellates an Open CASCADE open ruled
shell for ordered circular profiles. `mt_compute.py` interprets MT-authored
expressions and ordered calls to reusable MT definitions; B1's formulas and
section construction now live in MT. `geometry_primitives.py` samples resolved
circles for display. Native planar faces, bilinear-patch grids, local normals and multi-point
interpolation are now implemented in [B3–B5](B3_B5_IMPLEMENTATION.md). Arbitrary
surface sampling, general lofts and Rhino/GH equivalence remain unsupported or unverified; current boundaries, source locations and test
evidence are in [collection components](MT_COLLECTION_COMPONENTS.md) and the
[earlier common-language audit](MT_LIBRARY_LANGUAGE_AUDIT.md).
Collections and Geometry share `components` for instance declarations and one
`algorithm` body for dependency-resolved input bindings, expressions and ordered
control flow. Backend invocation also uses `algorithm { operation ...; arguments {...} }`.
Top-level/nested `expressions` and top-level `primitive` remain compatibility syntax
for saved projects and fixtures, not the current Standard Library form. CircularSection exposes
three editable source-backed component nodes; its calls run through mtCompute.
Generic Collections.Loop/Count calls specialize to typed ordinary recipe methods;
LinearStations and CircularSections now use the normal editable Node graph.
`studio_collection_editing.py` patches those calls into the MT draft, while
`mt_model_source.py` preserves their public library references on graph edits.
`mt_body_graph.py` projects remaining inline expression definitions from their
executable AST; these bodies are edited in MT Source. Primitive arguments are parsed and checked
against their operation contracts. `library_language_audit.py` checks every file
in Collections, Geometry and Math, while `mt_runtime_support.py` separates catalogue declarations
from actual execution support.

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
                  +--> point_line_evaluator.py --> points, lines, measurements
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

MT files are the authoritative model store. SQLite indexes are derived; bounded
native geometry operations call Open CASCADE through the evaluator. `studio_server.py`
serves the built React UI and exposes a small JSON API. The `.mt` files are the
saved model. Catalogs, architecture dictionaries, geometry dictionaries,
recipes, layout maps, and wireframes are derived or temporary working data.
Some internal dictionary fields still say `kg1` or `kg2` because they were
retained from the original codebase. The scoped knowledge tools now add a derived
SQLite index through `mt_knowledge.py` and `mt_index_extract.py`; `mt_reuse_match.py`
uses those records for read-only exact line-group matching. There is no RDF store,
separate graph database, general semantic reasoner, or independent saved recipe.
Standard definitions and each enabled user project are isolated; refer to the
root README for the knowledge API and CLI. Example classes now live under
`User Library/Examples` and have `Examples`-qualified namespaces.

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

## 2. The modeling method from the `.mt` author's point of view

An MT file declares one local class: `MT ClassName { ... }`. Its path supplies
the namespace. For example, `model_library/Standard Library/Geometry/02Points/PointXYZ.mt`
defines `Geometry.Points.PointXYZ` when referenced by another class: the numeric
folder prefixes are for ordering, not part of the qualified name. A file used
to create a new class must have a filename matching its MT class name.

The intended authoring sequence is:

1. Describe the class and its concepts in `naturalLanguage`. These are catalog
   metadata, not executable inference rules.
2. Declare configurable values in `configuration`, with types, units, optional
   domains, and defaults. The current native compiler's numeric subset is
   `Length`, `Angle`, `Ratio`, `Real`, and `Integer`.
3. For a reusable construction method, declare a `methodSignature` with typed
   geometry inputs and cardinalities, typed value inputs, and one or more
   output (multiple geometry outputs currently require an authored composite).
   Public outputs may use `source geometry.object` aliases. `objectMapping` can say which output-object property supplies a
   method port. This explicit signature is what the node editor uses for
   compatibility; legacy interface bundles alone are not sufficient.
4. Declare exactly one local frame in the single `geometry` block. Imported
   `Provided` objects may declare their geometric facts directly. A native
   descriptor may also declare an `engineering` product and components, and a
   `descriptor` metadata block.
5. Construct each derived object with a catalog method in the same block.
   Prefer `module Geometry.Profiles.RectangleProfile2 rib0 { ... };`: the
   method's output supplies the object type, and its value and geometry ports
   supply dimensions and position. For example, the rectangle method uses
   `ox`, `oy`, and `oz` inputs for translation. Older separate `geometry.object = module
   ...` and explicit module/realize/bindings forms remain readable, but
   authored `placement` and `profilePlacement` declarations are rejected.
   Structural assemblies group member objects; they do not position them.
6. Optionally keep diagram positions in `annotation { diagram { place ...; } }`.
   These are UI layout data embedded in the MT source, not geometric facts.

### Inheritance and replaceable components

`MT Child extends Package.Base { ... }` inherits a concrete algorithm class's
configuration, public ports and algorithm. A child can add declarations and
steps, and `redeclare output Solid solid source algorithm.cut.solid;` can
change the source of an inherited output while preserving its type. The
compiler resolves the parent chain inside the library scope and reports
cycles, unavailable classes and duplicate declarations. LOOM shows inherited
instances in the node graph and keeps the authored child in the source editor.

An algorithm can declare a replaceable component by naming its default class:

```mt
replaceable module Geometry.Points.PointXYZ center;
```

LOOM reads the Method interface from the default class's `implements` block.
Omit the alias to use the unqualified class name as the instance name, such as
`PointXYZ`. Use distinct aliases when placing the same class in multiple slots.
If a class implements multiple interfaces, specify which one the slot uses
with `replaceable module Geometry.Interfaces.PointConstructor center default Geometry.Points.PointXYZ;`.

Bind each interface input explicitly. Each replacement must declare
`implements` for that interface. Additional implementation inputs must have
defaults or be optional. The compiler selects the replacement and keeps the
instance bindings on the same alias.

```mt
MT OffsetCircularSection extends Geometry.Profiles.CircularSection {
  descriptor { usage Template; }
  algorithm {
    redeclare center = Geometry.Points.PointFromOrigin;
  }
}
```

The SQLite index records the base, the interface and the selected
implementation. LOOM uses the indexed interface and class signatures to offer
compatible implementations from the Standard Library and the active user project.
Open **User Library → WingTutorial → ConfigurableWingSkin → 3D** and choose
`WingTutorial.ThinAirfoilSection` for `root` under **Replaceable components**.
LOOM adds the explicit `redeclare` to the MT draft and evaluates the new wing
geometry. Use **Save MT file** to keep the choice.

In **MT source**, type `redeclare root =` inside an `algorithm` block to see
the same class choices. The editor also suggests classes after `module` or
`extends`, and typed ports after an instance alias followed by a dot. Press
**Enter** to insert a suggestion. Node Modeller shows the child file's own
declarations, with an `extends` node that links to the base MT definition.

A replaceable module may be inside a loop or a branch. Give the slot a unique
name in the class, and place its redeclaration at the top level of the algorithm.

Open **WingTutorial → ReplaceableWingChain → Configure → Instances**. Expand a
wing in **Wing loop** to set its span, sweep, rib count, and default rib thickness.
Set a wing's rib count to zero to remove its ribs. **Rib loop** groups generated
ribs by wing and exposes each rib's position and thickness. Save the MT file to
keep the settings. Each class selected under **Replaceable components** applies
to every call at that slot. Set `showWings` to False to see the ribs clearly in 3D.

Open **User Library → WingTutorial → RibVariants** to see an ordinary rib and
a derived `LightenedRib` with two through-holes. The derived rib inherits the
plate construction and routes its `solid` output through two native Boolean
cuts. Open **ThinWingSkin** to see the wing skin rebuilt with a compatible
airfoil at the root and tip. **OffsetCircularSection** shows the point swap.

The Standard Library review covered 182 existing files across all six
domains. The changes focus on places where a concrete alternative shares a
meaningful contract:

| Family | Application |
| --- | --- |
| Section placement | CircularSection can construct its center using PointXYZ or PointFromOrigin. |
| Curves | PolylineRows extends InterpolateRows and swaps the curve constructor used for each row. |
| Structural members | TubesAlongLines extends CylindersAlongLines. SupportColumns and SolidSpaceFrame accept either member constructor. TubularSupportColumns selects tubes while inheriting the support axes. |
| Airfoil geometry | The Standard Library AirfoilSectionConstructor defines the contract used by WingSkin. TangentAirfoilProfile and the tutorial airfoil conform to it. |
| Ordered collections | Series inherits Range. The deprecated MapStationsToProfiles inherits LoopStationsToProfiles. |

Use the declared primitive or data contract for fixed operations and records.
Generic collections already select callables through typed static Method
parameters.

`tests/test_mt_class_features.py` checks the complete Standard Library
catalogue, native rib geometry, wing, curve and member substitutions, scope,
compatibility errors and the stored graph relationships.

For a concrete example, `PointLineExample.mt` declares two Point objects and
one Line. Its `geometry` block creates each point with `PointXYZ`, passing
`configuration.startX` and similar parameters, then creates the line with
`TwoPointLine`, binding `startPoint` and `endPoint` to those same objects. The
recipe therefore contains three selected method instances and dependencies
from the line to the points. Changing a point parameter changes the evaluated
point coordinates and thus the line preview; it does not create a second line
or copy either method class into the example file.

`PointXYZ.mt` itself is a *method class*: its `methodSignature` exposes value
ports `x`, `y`, and `z` and a `Point` output, while `geometry` declares
the operation `pointXYZ`. `TwoPointLine.mt` exposes two cardinality `[1, 1]`
Point inputs and a Line output, with operation `lineBetweenPoints`. The
catalog reads these contracts; the evaluator recognizes those operations. The
operation is significant, not merely the class filename.

Native descriptor files such as `User Library/DescriptorReview/ThreeSectionWing.mt`
go further. They describe an engineering component with one local frame,
cross-sections sharing an imported profile, connected points, lines and support
planes, assembly membership, and symmetry. `PlaneThroughPointNormal` creates
each inclined support plane; `AngleNormalLine` rotates the span reference
direction within that plane, and `LineEndpoint` supplies the next segment's
start point. Each constructed object uses `module ClassName objectName { ... };`:
the library method's single output supplies the object type, `Derived` and
`Resolved` are inferred, and the file's sole local frame is used.
`GeometryGroup` constructs the two assembly memberships as ordered structural
facts; it does not fuse or mesh their members. The three imported cross-sections
remain descriptive `object` inputs with explicit point anchors
and profile scales, but their full profile geometry is descriptive. The preview
draws the authored-side point/line skeleton; it does **not** generate a wing
surface or mirror the geometry. An input-dependent method may remain unresolved
by itself until another class supplies its inputs.

This is a *declarative modeling plus explicit realization* approach: MT says
what objects, parameters, and relations mean, and identifies methods to realize
particular objects. It is not a general CAD scripting language in this app.
The supported executable preview is intentionally narrow: `pointXYZ`,
`pointOffset`, `lineEndpoint`, `lineBetweenPoints`, `angleNormalLine`,
`planeThroughPointNormal`, and authored point/line composites built from
supported operations. Other MT method declarations remain visible and
type-checkable where possible, but their CAD/analysis/production operations
are not executed here.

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

## 3. What happens in a normal UI session

### Open and inspect a class

1. `start-studio.ps1` runs `studio_server.py` after the UI has been built.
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
  check the request. `evaluate_point_line_recipe` resolves points, then lines,
  unit-aware expressions, constraints, and measurements. It returns a
  wireframe and warnings; evaluation never writes an `.mt` file.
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

## 4. Python files, one by one

The files below are grouped by responsibility, not alphabetically. Function
names in backticks are useful search points when following a request.

### HTTP, library, and workspace orchestration

#### `studio_server.py`

The HTTP entry point. `main` selects host/port, static UI directory, and
library root, then starts `ThreadingHTTPServer`. `StudioHandler` serves the
built UI and routes the library/workspace/edit/project/save/evaluate/create/
group/extract/composite API requests. JSON responses disable caching; request bodies
are capped at 2 MB and non-finite JSON constants are rejected. Its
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
validates the request and returns point/line preview results or warnings.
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

The local numeric preview engine. `parameter_quantities` applies overrides,
ranges, editability, and unit conversion. `evaluate_expression` walks a
restricted Python AST for arithmetic, trigonometry, coordinates, anchors,
composite inputs, and plane helpers while enforcing dimensions and complexity
limits. `evaluate_point_line_recipe` recursively resolves produced or
source-provided points, checks cycles and composite constraints, creates line
edges from two distinct endpoints, and returns a meter-based wireframe,
measurements, effective parameter values, and warnings for unsupported
operations. It neither calls CAD software nor mutates the saved MT source.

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

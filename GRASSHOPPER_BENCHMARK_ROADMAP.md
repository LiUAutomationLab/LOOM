# MT Studio geometry-automation benchmarks and roadmap

2026-10-30 application demonstration: [SaddleRoof and SaddleDiagrid](SADDLE_ROOF_IMPLEMENTATION.md)
reuse the B3–B5 foundations with explicit MT connectivity and native straight
solid members. They are application demonstrations, not additions to B1–B5 or
proof of Rhino/LunchBox/Pufferfish equivalence.

2026-10-30: [B2 reference acceptance infrastructure](B2_REFERENCE_ACCEPTANCE.md)
now fixes small/nominal/larger cases and saves real MT measurements, capture
mapping and an explicit numerical acceptance record. The user confirmed no
Rhino runtime is available; actual GH captures remain pending, so B2 is **not
accepted**. Follow-on reference acceptance is B3 → B4 → B5; B1 smooth loft is a
separate geometry capability task.

2026-10-30: [active B1–B5 source migration completed](ACTIVE_BENCHMARK_MIGRATION.md)
across all 11 root, example and library MT files. This unifies authoring and
presentation; Rhino/Grasshopper numerical reference comparisons remain pending.

Current delivery: B1–B5 are the active benchmark set. Previous User projects are
under `model_library/User Library/old`. See [selective updates, archive and the
latest Standard Library audit](SELECTIVE_UPDATES_AND_ARCHIVE.md). Older scope
and implementation notes below are historical where they differ.


2026-10-29 current implementation: [B3–B5 and KG Algorithm visibility](B3_B5_IMPLEMENTATION.md).
The three new projects pass their stated local geometry/source invariants; this
is bounded native capability, with Rhino/GH numerical comparison still pending.
The older status/gap notes below describe their dated checkpoints.


Original design/handoff checkpoint, prepared on 2026-10-23 for
branch `codex/grasshopper-benchmarks`, based on local commit `ec4605b`.

Current B2 update: [B2 Simple truss](B2_SIMPLE_TRUSS_IMPLEMENTATION.md) implements the
straight-baseline/native-sphere slice with local geometry/source/UI checks. B3 is next;
ThreeSectionWingLoft is deferred. Rhino/GH numerical comparison remains pending.

Implementation update: the confirmed suite contains eight cases: the three
existing RibFrameRectangles, StraightWall, and ThreeSectionWing models plus
B1–B5 below. Explicit public exports, typed scalar/list connections, and a
constrained executable B1 open ruled loft are now implemented. The current acceptance
matrix are recorded in [GRASSHOPPER_BUILD_PROGRESS.md](GRASSHOPPER_BUILD_PROGRESS.md).
This update does not mark any GH benchmark complete.

2026-10-26 correction: B1's station/radius laws and mapped low-level section
construction now live in MT. See [the current implementation report](B1_MT_DRIVEN_MODELLING.md).

## 1. Purpose and governing decisions

2026-10-27 project-separation instruction: the MT1–MT3 improvements must be newly
authored in independent projects `RibFrameCollections`, `StraightWallSolid`, and
`ThreeSectionWingLoft`. Preserve the DescriptorReview originals for comparison.
See [the implementation/comparison plan](BENCHMARK_REIMPLEMENTATION_PLAN.md) and
`tests/benchmarks/revisit_baselines.json`. These project roots are created; their
frame and wall models are now implemented; the wing remains pending. See
[the wall report](STRAIGHT_WALL_SOLID_IMPLEMENTATION.md). Compare both visible nodes and total
project-owned authored instances, with shared helpers and runtime expansion reported.

MT Studio should acquire the useful geometry-automation behavior of Rhino and
Grasshopper without becoming a visual copy of Grasshopper. The goal is one
versioned, typed, executable MT model that can be edited, inspected, evaluated,
previewed, and traced. A tidy canvas is necessary, but it does not compensate
for missing collection semantics or a missing geometry operation.

Keep these boundaries explicit:

- MT source is the durable, reviewable authoring definition. A graph edit must
  produce a validated source edit or remain clearly labelled a preview.
- The executable dependency graph creates geometry. SQL/KG indexes describe
  and help query it; they do not substitute for evaluation.
- A method definition, a method instance, and an instance's output geometry are
  different entities. The default canvas should show the method instance, not
  automatically create a visible box for each resulting geometric object.
- Generated geometry retains a path back to its component, instance, port,
  collection index, source expression, and evaluation status.
- Reusable user MTs remain first-class components. `ConceptAircraft` already
  instantiates separate Fuselage and Wing files; retain that separation.
- Preview and save/export are different actions. A missing geometry backend
  must be reported as unsupported, not represented by a plausible drawing.

The McNeel teaching guide uses item, list, and tree data structures, along with
ordered lofts, patterned lists, nested grids, and interpolation. It supplies
downloadable `.gh` definitions for the five benchmarks below:

- Data structure tutorials:
  https://developer.rhino3d.com/guides/grasshopper/gh-algorithms-and-data-structures/data-structures/
- Advanced data structure tutorials:
  https://developer.rhino3d.com/guides/grasshopper/gh-algorithms-and-data-structures/advanced-data-structures/

The GH files are external reference artifacts, not files to copy into this
repository. The acceptance criteria below define what MT Studio should do.

## 2. Benchmark suite

### B1. Variable-thickness pipe: ordered stations and loft

Reference: McNeel tutorial 2.5.1, "Variable thickness pipe".

Definition:
https://developer.rhino3d.com/guides/grasshopper/gh-algorithms-and-data-structures/data-structures/Tutorial-2-5-1-Variable-thickness-pipe.gh

Grasshopper generates positions along an axis, sorts them, constructs circles
with varying radii, and lofts the ordered circles. An unsorted profile list can
produce an incorrect or self-crossing result. For the MT benchmark, use a
deterministic radius law or a seeded random sequence to make comparison stable.

Required MT capabilities: `List<Station>` or equivalent, `Series`/`Range`,
curve evaluation, sorting that preserves paired values, local planes, circles,
ordered `List<Profile>`, executable loft, and a surface preview.

Acceptance: changing station count or radius controls recomputes the surface;
each station has a stable index and can be selected in 3D; the loft input order
is inspectable; the system view contains a few operations rather than one node
per circle. Compare sampled section centers/radii and surface bounds against
the reference definition for fixed parameters.

Product relevance: replaces the fuselage's individually authored stations and
wireframe-only surface approximation with a reusable station/loft model.

### B2. Simple truss: patterned geometry and multiple outputs

Reference: McNeel tutorial 2.5.3, "Simple truss".

Definition:
https://developer.rhino3d.com/guides/grasshopper/gh-algorithms-and-data-structures/data-structures/Tutorial-2-5-3-Simple-truss.gh

Grasshopper divides a baseline into spans, selects alternating points, moves
one set, creates ordered beam paths, and places joint spheres.

Required MT capabilities: divide curve, index/pattern filtering, translate,
weave/interleave, polyline, sphere, and named outputs for beams and joints.
The separate outputs must be directly connectable without inventing an
additional object-selection step.

Acceptance: span count changes regenerate all members; alternating pattern and
beam connectivity are correct; beams and joints can be hidden/inspected
separately; selecting joint 6 in 3D locates its generated instance and inputs.
No manual declaration of each point, line, or sphere is needed.

Product relevance: reusable frame/rail construction in aircraft and building
models, and a first test of one input set producing several typed outputs.

### B3. Sloped roof: one component repeated over a nested structure

Reference: McNeel tutorial 3.7.1, "Sloped roof".

Definition:
https://developer.rhino3d.com/guides/grasshopper/gh-algorithms-and-data-structures/advanced-data-structures/Tutorial-3-7-1-Sloped-roof.gh

Grasshopper turns the B2 truss into a repeated component, varies height by
position, and connects neighboring trusses. This tests a grid of points and
curves, not merely a flat list.

Required MT capabilities: map a reusable component over a list, preserve
per-instance outputs, structured row/column or path-keyed collections, a
transpose/flip operation, and neighboring-instance connections.

Acceptance: change both truss count and per-truss height law; all individual
trusses and cross-connections update; identities such as `truss[4].topBeam`
remain traceable; branch shape and counts are shown on ports; no cross-links
connect the wrong rows after a count change.

Product relevance: a direct model for repeated ribs, spars, frames, and other
assemblies constructed from the same MT definition.

### B4. Diagonal triangular panels: topology and surfaces

Reference: McNeel tutorial 3.7.2, "Diagonal triangles".

Definition:
https://developer.rhino3d.com/guides/grasshopper/gh-algorithms-and-data-structures/advanced-data-structures/Tutorial-3-7-2-Diagonal%20triangles.gh

Grasshopper takes two neighboring points in a grid, moves a third point, groups
corresponding triples, creates closed boundaries, then creates surfaces.

Required MT capabilities: stable grid addressing, relative neighbor selection,
boundary creation, planarity/closure validation, surface construction, and
per-panel identity. Explicit handling of boundary cells is required.

Acceptance: changing row/column counts or offset regenerates the panels with
no dangling boundary references, wrong diagonals, missing faces, or accidental
cross-cell connections. Selecting a panel reveals its three source point
addresses and its upstream geometry.

Product relevance: geometric replacement planning must validate topology and
geometry, not merely find type-compatible classes in KG data.

### B5. Woven curves: interpolation, alternating selection, local normals

Reference: McNeel tutorial 3.7.5, "Weaving".

Definition:
https://developer.rhino3d.com/guides/grasshopper/gh-algorithms-and-data-structures/advanced-data-structures/Tutorial-3-7-5-Weaving.gh

Grasshopper partitions alternating grid points, moves them above/below a
surface, interpolates curves in one direction, flips the grid, and repeats the
process across it. The advanced variation moves points along surface normals.

Required MT capabilities: arbitrary-length interpolating curves, selection by
index pattern, structured transpose, evaluate surface normal/local frame, and
correct point-to-normal matching. The current special two-endpoint Hermite
preview is insufficient for this benchmark.

Acceptance: both curve directions are present; the alternation is consistent;
changing grid size or source surface preserves the pattern; the normal-driven
version follows local normals rather than world Z; each curve is traceable to
its ordered point list.

Product relevance: wing profiles, surface-guided curves, and any collection of
curves built from varying section points.

## 3. Current repository: strengths and gaps

Useful code and data anchors (paths are relative to the repository root):

- `model_library/User Library/old/ConceptAircraft/ConceptAircraft.mt` already
  composes `old.ConceptAircraft.library.Fuselage` and `.Wing` and binds many design
  parameters. Do not flatten this high-level model into all internals.
- `model_library/User Library/old/ConceptAircraft/library/Fuselage.mt` declares
  stations, points, and rails explicitly. It is a concrete migration target for
  B1 and B3-like repetition.
- `model_library/User Library/old/ConceptAircraft/library/Wing.mt` defines root and
  tip airfoil splines with tangent controls. It is a concrete target for B5 and
  later surface lofting.
- `model_library/Standard Library/Geometry/06Solids/GuidedLoft.mt` and
  `07Operations/MultiSectionSurface.mt` declare higher-level geometry methods.
  Their presence in the catalogue does not mean the current wireframe
  evaluator can realize them.
- `kg2_methods.py::_method_signature` parses cardinalities and exactly one
  primary `output`; `expose` ports are separate. It does not encode a list/tree
  shape or a general multi-output function contract.
- `mt_descriptor_compile.py::Compiler.recipe` builds method instances with
  `output_object_id`, input object IDs, expressions, and value bindings. This is
  the natural starting point for a typed intermediate representation.
- `recipe_contract.py::validate_recipe` validates method selection, types,
  cardinalities, and cycles. Extend this central validator rather than keeping
  separate compatibility tables in the browser.
- `point_line_evaluator.py::evaluate_point_line_recipe` evaluates a bounded set
  of operations and emits warnings for unsupported operations. It samples only
  a two-point, endpoint-tangent spline in `preview_spline`.
- `ui/src/NodeModeller.jsx` currently creates nodes for method instances,
  objects, and parameters and arranges many of them by dependency level and
  row. It already has composite toggling, typed handles, and React Flow; retain
  those useful parts, but change the default projection and layout.
- `studio_library_workspace.py` returns source-backed temporary recipes. Map
  any graph-authoring feature to a source patch or clearly label it an unsaved
  preview. Do not quietly establish a second persisted model.

## 4. Target architecture

### 4.1. One source, one executable graph, several projections

Suggested flow:

```text
MT source -> parser/AST -> typed graph IR -> evaluator -> geometry results
                         |                  |               |
                         |                  |               -> 3D preview/export
                         |                  -> diagnostics and provenance
                         -> node projections and KG/SQL index
```

The graph IR should include: method-definition revision, instance ID, stable
port ID, source span, typed expression, units, cardinality, collection shape,
input bindings, output identities, evaluation backend, and result status. The
IR is not a separate user-authored document. Graph edits produce validated MT
source patches and are immediately recompiled to confirm round-trip equality.

Separate these object levels in data and UI: definition, instance, output
collection, generated element. Use stable generated paths such as
`fuselage.stations[4].profile`, not incidental array positions alone. Define
the identity behavior when counts change (unchanged earlier indices remain
stable; removed indices disappear with an explicit diff).

### 4.2. Typed collection semantics

Start with `Item<T>` and ordered `List<T>` rather than copying all Grasshopper
data-tree behavior. Add explicit `map`, `zip`, `pairwise`, `range`, `sortBy`,
`filter`, `interleave`, and `transpose`. B3/B4 require a path-keyed or
rectangular grid type. A later tree type can represent variable-depth,
variable-length branches if benchmarks or actual user projects require it.

An input mismatch should not silently repeat the last element. Matching mode
must be explicit (`strict`, `broadcast`, `shortest`, `cross`, etc.), visible on
the connection or receiving port, and covered by tests. Preserve ordering and
paired metadata through sorting and filtering.

### 4.3. Geometry execution

Keep the existing point/line evaluator as a fast, bounded preview path. Add a
geometry-backend interface returning typed results, tessellated preview,
diagnostics, and provenance. Evaluate Rhino.Compute or another proven kernel
in a bounded spike before choosing one. No new hand-built NURBS, loft, or
boolean engine should be hidden inside the React UI.

Each library method needs a capability declaration such as `descriptive`,
`wireframe`, `curve`, `surface`, or `solid`, with backend/version support. A
node with an unsupported operation must say so. Validate units, degenerate
inputs, section ordering, curve directions/seams, and tolerances at the
operation boundary. Recompute only downstream nodes after input changes;
cache by input and definition revision, with cancellation for superseded runs.

### 4.4. Node modeller projection and layout

Default views, in order of increasing detail:

1. System view: high-level MT instances and their significant public ports.
2. Method view: executable stages within one selected MT. Show inline literals
   and expressions where possible, not one top-level box per scalar.
3. Instance view: a generated section, truss, panel, or curve and its exact
   parameters, source expressions, and upstream/downstream consumers.

Independent groups stay open until the user closes them. An overview of B1
could show `Stations -> Profiles -> Sort -> Loft -> Surface`, while inspecting
station 4 reveals its plane, radius, and circle. The canvas should not need to
display every generated circle to prove that it exists.

Use a layered, left-to-right dependency layout with meaningful lanes for
inputs, operations, and outputs. Reserve node dimensions from actual port
counts, route and bundle repeated edges, avoid label/wire intersections, and
keep user-pinned positions through local re-layout. Keep the canvas usable at
desktop and mobile widths. Zoom may reveal more labels and port detail, but
must not change the underlying evaluation or silently hide errors.

Port badges should show type, units, collection shape, count, and state, e.g.
`Profile[] / 12 / valid`. Hovering highlights corresponding 3D results and
upstream/downstream graph paths. Clicking a 3D result focuses its producing
instance in Node and its source span in MT Source. Per-node status should show
`valid`, `stale`, `computing`, `unsupported`, or `failed` and a specific reason.

The KG remains a discovery and reasoning view: find candidate producers,
consumers, and substitutions. Its evidence does not by itself prove that a
proposed replacement has valid geometry. A reviewed plan must still compile,
evaluate, compare geometry, and show its source diff before application.

## 5. Delivery sequence

### Phase 0. Baseline and executable benchmark fixtures

Record fixed inputs and expected structural outputs for B1-B5. Preserve the
official GH references and screenshots/measurements taken in a controlled
Rhino environment where available. Do not depend on a GH binary being
parseable by the MT test runner. Add a benchmark matrix: unsupported,
partial, or passing for graph, evaluation, 3D, provenance, and source round trip.

### Phase 1. B1 vertical slice

Implement ordered lists, stations, section circles, and a real loft through a
backend spike. Render both section curves and the resulting surface. Create a
compact graph projection and bidirectional selection for this model. The
smallest useful deliverable is B1 passing end to end, not a generalized new
canvas in isolation.

### Phase 2. B2 and reusable multiple outputs

Add pattern selection, polyline/joint operations, and named multi-outputs.
Prove span-count changes preserve sensible generated identities and that the
default canvas remains compact while the inspector can see every member.

### Phase 3. B3 and B4 structured collections

Add repeated method instances, grid/path addressing, transpose, neighbor
selection, boundary checks, and per-cell surface creation. Test row/column
count changes and edge cases explicitly.

### Phase 4. B5 and aircraft migration

Add multi-point interpolation and local normal frames. Migrate Wing to use
the richer curve operation and Fuselage to use parametric sections/loft.
`ConceptAircraft` remains three MT files and displays as a small high-level
assembly. Keep old MT files readable or provide a documented migration.

## 6. Test and review requirements

- Unit-test parser, type/shape validation, matching, ordering, identity, and
  dependency invalidation independently from rendering.
- Geometry tests compare stable measurements and invariants, not only pixel
  snapshots: counts, endpoints, bounds, closure, normals, and continuity.
- Browser tests cover graph navigation, independent expansion, layout
  persistence, port inspection, and 3D/Node/Source linked selection.
- Verify desktop and mobile screenshots and 3D canvas pixels are nonblank and
  framed; test changing inputs while a previous evaluation is running.
- Include a source round-trip test for every editable graph operation. Reload
  must recreate the same graph and geometry without hidden browser state.
- Never treat passing KG lookup as proof of executable geometry. Show backend
  capability and runtime diagnostics on each operation.

## 7. Git state at handoff

The previous `mt-only` working tree was committed locally as `ec4605b`
(`Add KG aggregation viewer and teaching notebooks`). A push to the configured
GitLab `origin` was attempted but blocked by the workspace's external-
publishing review because it did not accept the destination and payload as
specifically authorized. Do not bypass that rejection with another transport.
The new local branch `codex/grasshopper-benchmarks` starts at that commit.
Check actual Git status and remote tracking state before relying on this note;
the handoff files themselves may have a later local commit.

Baseline checks completed before the branch: `npm.cmd run build` in `ui`,
`node test-aggregation.mjs` in `ui`, and both
`.venv/Scripts/python.exe tutorials/check_course.py` and
`.venv/Scripts/python.exe tutorials/check_kg_series.py` from the root. All
passed; the Vite build reported only its existing bundle-size warning.
These are historical results. The standalone `tutorials` package and Word
tutorial were removed on 2026-11-02; its check commands are no longer available.

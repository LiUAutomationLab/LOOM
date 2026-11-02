# Eight-benchmark implementation progress

2026-10-29 latest delivery: [B3–B5 implementations and KG correction](B3_B5_IMPLEMENTATION.md).
Three independent projects now provide native roof/truss reuse, diagonal faces,
and interpolated woven curves on sampled native bilinear patches. Root graphs
contain 3, 3 and 5 actual MT calls. Fifteen reusable MTs are in Standard Library.
Algorithm is visible in KG. Numerical GH comparison and arbitrary surface support
remain pending; ThreeSectionWingLoft stays paused. Earlier notes below are historical.


Follow-up: the B2 `Truss.mt` helper now also uses `components` + `algorithm`.
Its geometry, public outputs and eleven saved node positions are preserved.
The remaining 29 User Library files are unchanged.


2026-10-29: [Unified algorithm implementation](MT_UNIFIED_ALGORITHM.md) replaces
separate executable body modes in all 103 executable-form Standard Library MTs.
Component bindings, scripts and backend invocations now share one `algorithm`
body form. The 32 interfaces/domain declarations and all 30 User Library files
are unchanged. This is language/authoring consolidation; benchmark capability
has not expanded. ThreeSectionWingLoft remains paused.

Earlier deliveries below are historical.

2026-10-28 latest delivery: [all 135 Standard Library MTs migrated](MT_STANDARD_LIBRARY_MIGRATION.md)
to the common component/expression/algorithm/primitive and contract structure.
The 30 User Library files are unchanged. B1 native loft, B2 and the independent
frame/wall regressions still pass. The full suite retains older workflow/fixture
failures documented in the report; repairing those is the immediate follow-up
before B3 structured collections. ThreeSectionWingLoft remains paused.

2026-10-28 current delivery: [High-level MT modelling](MT_HIGH_LEVEL_MODELLING_IMPLEMENTATION.md), guided by the [Grasshopper blueprint](GRASSHOPPER_MODELLING_BLUEPRINT.md). Twelve new reusable definitions are all in Standard Library. Truss now composes eight MT operations; Wall composes four. Explicit Dataflow execution resolves dependencies across sections, and compact Modelling view retains source-backed editing. Selected regression: 189 tests, 186 passed, three B3–B5 skips; 53 UI tests passed. B3 structured outputs/transpose remain next.

2026-10-28: [Collection logic and control-flow graphs](MT_COLLECTION_LOGIC_IMPLEMENTATION.md) now add typed Booleans, conditions, twenty actual Collections MT definitions, expandable source-backed loops/branches, and connected list producers in Truss and Wall. CollectionLogicProof demonstrates conditional native geometry. Selected regression: 180 tests, 177 passed, three B3–B5 cases skipped; 51 UI helper tests passed. B3's explicit structured outputs/transpose remain next.

Current implementation: [B2 Simple truss](B2_SIMPLE_TRUSS_IMPLEMENTATION.md).
An independent project now produces MT-authored ordered beam polylines and native sphere joints.
The nominal B2 acceptance is executable; only B3–B5 remain skipped. B3 is next and the wing is deferred.
Earlier snapshots below are historical.

Current implementation: [StraightWallSolid](STRAIGHT_WALL_SOLID_IMPLEMENTATION.md).
The second independent project now produces a native closed solid with nominal volume 2.7 m³,
an independent axis and a twelve-edge skeleton. Profile construction and modelling intent are MT-authored.
ThreeSectionWingLoft is the next independent project. Earlier status snapshots below are historical.

Current implementation: [readable MT loops and RibFrameCollections](RIBFRAME_COLLECTIONS_IMPLEMENTATION.md).
The independent frame matches the original 28-point/52-line baseline and supports 2–64 ribs.
Map now uses explicit `for each` / `append` source. The new wall and wing projects remain pending.
The snapshots below are historical; their next-step recommendations have been superseded.

Current follow-up: [shared MT parameters and Collections math](MT_SHARED_PARAMETERS_AND_COLLECTIONS_MATH.md).
Input MT controls, Configure and 3D share source-backed editors. LinearStations now
uses generic Map with explicitly bound context; math computations live in Collections/Math.
MT-defined record schemas and generic canvas creation remain next work. The snapshots below are historical.

Latest local revision: [executable generic Map and typed configuration](MT_GENERIC_MAP_CONFIGURATION.md),
following the [explicit Collections/Range I/O proof](MT_EXPLICIT_COLLECTIONS_RANGE.md).
CircularSections now reaches a real Map<Station,Profile> MT implementation, also
tested as Map<Integer,Point>. Geometry construction belongs to MT geometry adapters.
Configure edits typed defaults in MT source. LegacyMap/Count remain explicitly
elsewhere; unary generic Map support is not eight-benchmark completion.
Earlier snapshots below remain historical.

This report describes the 2026-10-23 snapshot. See
[B1 MT-driven modelling](B1_MT_DRIVEN_MODELLING.md) for the 2026-10-26 correction:
MT-authored laws, ordered mapping of a reusable section MT, removal of authored
compatibility markers, and current verification/limitations.

2026-10-23 — local branch `codex/grasshopper-benchmarks`.

## Delivered: explicit exports, typed values, and a constrained executable B1

MT source remains the durable model. The canvas, port graph, station elements,
meshes, and SQLite indexes are derived. No canvas model or generated BRep is
used as a second authoring source.

B1 now executes through Open CASCADE. The implemented result is an **open ruled
shell through coaxial circular sections**. It is not a capped solid, a hollow
wall-thickness pipe, a smooth loft, or a verified numerical reproduction of the
Rhino/GH definition. B2–B5 have not been implemented.

A subsequent review exposed an unresolved architectural issue: CircularSections
is a Python-backed collection wrapper and still contains an authored legacy
geometry-output marker alongside its typed public output. This is not yet
general MT-authored mapping of low-level circle components. See
[the implementation handoff](GRASSHOPPER_IMPLEMENTATION_HANDOFF.md) for the
precise distinction, corrected claims and immediate next engineering step.

### Public class interfaces

An MT class exports only `output`/legacy `expose` declarations in its
`methodSignature`. Child membership does not export child results. VariablePipe
exports exactly `skin`, `stations`, `sections`, and `count`:

```mt
methodSignature {
  value Integer stationCount source configuration.stationCount;
  value Length length source configuration.length;
  value Length radius source configuration.radius;
  value Ratio variation source configuration.variation;
  output Surface skin source geometry.loft;
  output List<Station> stations source geometry.ordered.stations;
  output List<Profile> sections source geometry.sections.profiles;
  output Integer count source configuration.stationCount;
}
```

Its LinearStations child also produces positions/radii, but these are not
VariablePipe outputs. The system card exposes only the four declared ports.
Opening a class shows its declared interface separately from its internal
operations. Each component still expands independently.

The compiler rejects caller connections into undeclared child outputs, including
references inside assembly membership. Explicit instance overrides can address
siblings within the same component scope; this does not promote them to class
outputs. Legacy numeric references to declared inputs remain available for
existing source overrides, without creating public output sockets.

The compatibility migration declares RectangleProfile2's four corners and four
edges explicitly, because existing RibFrameRectangles and StraightWall already
consume them. RibFrameRectangles and its unreused test fixture now reference the
ds template's declared rail aliases. Reuse, construction-between, extraction,
and source serialization now write public aliases rather than private members.
The existing three benchmark geometries are retained.

### Typed values and connections

Supported numeric item types are Length, Angle, Integer, Real, and Ratio.
Ordered numeric lists accept literal elements with unit checking. The station
pipeline additionally produces/consumes `List<Station>` and `List<Profile>`.
Scalar numeric outputs can feed existing low-level MT methods such as PointXYZ.
Typed composite outputs can map to configuration values or explicitly declared
child result ports. Single geometry-output aliases are also supported.

- Ports include item/list shape, element type, canonical units where applicable,
  and strict matching. Metres/radians are canonical runtime units.
- List/item mismatches do not broadcast or repeat the last element. StationPairs
  requires equal list lengths and preserves each position/radius pair.
- Connections retain exact source instance/port endpoints and derived result
  expressions. Type mismatches, forged addresses, declaration/implementation
  mismatches, malformed bindings, and dependency cycles are rejected.
- Runtime operations have trusted contracts checked against MT signatures.
  Changing a declared Length result to Angle does not change implementation units.
- KG extraction keeps identically named input and output ports separate and
  preserves the configuration/geometry namespace of exported sources.
- Source projection serializes port references as `geometry.instance.port`.
  Reconnection inside an expanded instance produces a scoped MT override, not a
  flattened canvas definition. Two subsequent round trips are tested.
- The UI provides compatible value-source choices, typed output handles, ordered
  result counts, scalar values, list inspection, disconnect, undo, and source
  projection. Copied endpoint IDs and expressions remap together.

Internally the old geometry recipe still has a private assembly carrier for
methods with typed/multiple results. Scalar/list data are not fake geometric
objects. The generated `mtOutputs` adapter is not a public socket and is not emitted
into MT source. However, typed primitive wrappers still contain an authored
legacy `output GeometryCollection result` marker. Removing that marker and
separating signature-driven discovery from the old geometry recipe are
unresolved work; see the implementation handoff.
A complete port-native runtime replacing all legacy `output_object_id` code is
not part of this slice.

### B1 dataflow and geometry

```text
B1VariableThicknessPipe.mt
  VariablePipe instance (four public exports)
    LinearStations -> ordered positions/radii lists
      -> StationPairs (strict zip, stable indices)
      -> SortStations (ascending position, preserve records)
      -> CircularSections (local +X normals, circles in YZ planes)
      -> LoftSurface (Open CASCADE open ruled shell)
      -> validated BRep + tessellation -> 3D mesh
```

For index i, t = i/(count-1), position = length*t, and
radius = baseRadius*(1 + variation*sin(2*pi*t)). Count is bounded to 2..64.
The example defaults to seven stations; the benchmark register's fixed nominal
case uses twelve stations, length 10 m, base radius 0.5 m, and amplitude 0.15 m.

The backend uses `BRepOffsetAPI_ThruSections` with isSolid=false, ruled=true,
compatibility checking, and 1e-7 m construction tolerance. It validates the BRep,
measures bounds/area, and tessellates using OCCT's mesher. There is no fallback
surface. Missing backend, invalid frames, duplicate/reversed positions, and
nonpositive radii produce diagnostics and no executable surface result.

Unchanged profile tuples reuse a bounded 24-entry kernel-result cache. Result
copies prevent consumers mutating cached mesh data. General graph-incremental
scheduling and cancellation of an in-flight kernel call are not implemented.
The UI retains its latest-response guard and locks edits during source validation.

The nominal proof is reproducible:

```powershell
uv pip install --python .venv/Scripts/python.exe -r requirements-geometry.txt
.venv/Scripts/python.exe verify_b1.py
```

`requirements-geometry.txt` pins cadquery-ocp 7.9.3.1.1. This environment has the
backend installed. `verify_b1.py` writes `output/b1-proof/nominal.brep` and
`output/b1-proof/report.json`, then reloads and validates the native BRep.
These are derived proof artifacts, not model source.

Nominal proof measurements:

- 12 stations, 11 kernel faces, 4,407 mesh vertices, 6,804 triangles.
- Kernel area: 31.483704719924475 m².
- Independent sum of frustum areas: 31.48370471992447 m².
- X bounds: approximately 0..10 m (1e-7 m kernel tolerance).
- Y/Z bounds: approximately ±0.6484733163 m.
- Native BRep reload: valid. Kernel shape is explicitly checked to be a non-closed shell, and preview triangles are checked to have nonzero area.

Separate tests intersect the actual kernel shape with planes at authored station
positions and intermediate positions. Sampled section centers/radii match the
station records and the ruled interpolation, within 1e-6 m. This is stronger
than checking circles drawn next to a descriptive surface declaration.

### Node and 3D behavior

The system view contains one VariablePipe instance and four design parameters.
Its expanded method view adds five operations, independent of station count.
There is no node per generated circle.

Each generated section has a stable path such as
`geometry_pipe_sections.profiles[4]`, a station index, position, radius, normal,
producer ID, public output port, and upstream list bindings. Surviving indices
retain their IDs across count changes. Removed selected stations are cleared.

3D renders the OCCT triangle mesh and section rings. Surface selection and station
selection remain distinct. The inspector shows backend/version, shell kind,
validation state, face/triangle counts, area, and the actual loft input order.
Selecting station 4 reveals its values and producing operation; Node opens the
containing component and selects the sections operation. MT declaration jumps to
the caller's authored component declaration. Source selection now correctly maps
Python spans through Windows CRLF and browser UTF-16 normalization.

Browser checks cover list-port reconnection, valid MT override generation, undo,
count changes 7 -> 12 -> 2 and back, removed selection cleanup, exact source span,
compact public ports, expanded pipeline, and desktop/mobile mesh framing.
Screenshots:

- `output/b1-desktop-surface.jpg`
- `output/b1-desktop-pipeline.jpg`
- `output/b1-desktop-ports.jpg`
- `output/b1-mobile-surface.jpg`
- `output/b1-mobile-ports.jpg`

At 390 × 844, the measured 3D canvas is 354 × 451 and graph canvas 354 × 393;
both visibly render. Browser checks were run through the browser tool. Pure UI
projection/selection tests are repeatable Node scripts; a standalone automated
browser regression runner has not been added.

### MT file inventory

New reusable standard MTs:

- `Standard Library/Collections/LinearStations.mt`
- `Standard Library/Collections/StationPairs.mt`
- `Standard Library/Collections/SortStations.mt`
- `Standard Library/Collections/ScaleLength.mt`
- `Standard Library/Geometry/05Profiles/CircularSections.mt`
- `Standard Library/Geometry/07Operations/LoftSurface.mt`

New user MTs:

- `User Library/GrasshopperBenchmarks/B1VariableThicknessPipe.mt`
- `User Library/GrasshopperBenchmarks/library/VariablePipe.mt`

Earlier named-output fixtures remain:
`PortBenchmarks/NamedOutputExample.mt` and `PortBenchmarks/library/PointPair.mt`.
RectangleProfile2 gains explicit exports; RibFrameRectangles receives alias-only
consumer migration. StraightWall, ThreeSectionWing, ConceptAircraft, Wing and
Fuselage source files are not rewritten. Existing GuidedLoft and
MultiSectionSurface declarations do not gain runtime support from this change.

### Acceptance matrix

| Case / criterion | Result | Limit |
| --- | --- | --- |
| B1 explicit public ports and typed connections | Pass | Item/ordered-list subset; private runtime adapter remains |
| B1 ordered stations and paired radii | Pass | Straight +X axis, deterministic sinusoidal radius law, 2..64 stations |
| B1 real loft and geometry invariants | Pass for ruled shell | No smooth loft, caps, solid or material wall thickness |
| B1 mesh preview and parameter recomputation | Pass | OCCT backend must be installed |
| B1 compact graph and generated station inspection | Pass | General large-port grouping/layout redesign remains future work |
| B1 provenance and MT source round trip | Pass | Scoped overrides tested; no general arbitrary component substitution |
| B1 Rhino/GH numerical comparison | Pending | No controlled Rhino/GH measurements captured |
| MT1 RibFrameRectangles | Baseline retained: 28 points / 52 lines | Variable rib count and mapping remain unsupported |
| MT2 StraightWall | Baseline retained: 14 points / 13 lines | Executable extrusion/solid remain unsupported |
| MT3 ThreeSectionWing | Baseline retained: 7 points / 8 lines | Section skinning and mirroring remain unsupported |
| B2 Truss | Unsupported | Four remaining GH benchmark skips include this case |
| B3 Roof | Unsupported | Map/grid/neighbor connections not delivered |
| B4 Triangles | Unsupported | General panel surfaces/topology not delivered |
| B5 Weaving | Unsupported | Arbitrary interpolation/local-normal mapping not delivered |

The register stays at eight cases. B1 is marked partial because reference
comparison and smooth-loft equivalence remain unverified. Its kernel acceptance
is executable rather than skipped. B2–B5 remain explicit unimplemented skips.
ConceptAircraft is a compatibility check, not one of the eight benchmarks.

## Verification

- `tests.test_b1_geometry`: real kernel sections, bounds/area, mesh indices,
  count/radius updates, list units/ordering/strict matching, public boundaries,
  invalid inputs, missing backend, cache isolation, KG ports, low-level reuse,
  source projection/save/reload and actual HTTP workflow.
- `tests.test_named_outputs`: retained geometry-port and HTTP source lifecycle.
- `tests.test_benchmark_baseline`, `tests.test_recipe_contract`, and
  `tests.test_concept_aircraft`: nominal B1, existing baselines and compatibility.
- `ui/test-b1-ports.mjs`, `ui/test-component-ports.mjs`,
  `ui/test-geometry-selection.mjs`, `ui/test-extracted-class-layout.mjs`: 24 Node
  test-runner cases pass. Vite production build passes with existing bundle-size
  and upstream `use client` warnings.
- `verify_b1.py`: native BRep construction/export/reload and independent area proof.

The full repository suite was already failing on the starting commit (missing
example/import fixtures and stale counts). The earlier untouched Git archive
baseline is recorded in `output/ports-baseline-unsandboxed.log`. New public-port
checks also exposed old generators that wrote private member names; these were
fixed and checked through reuse/construction/extraction tests. The final focused run is `output/b1-focused-final.log`: **50 cases, 46 passing
and four intentional B2–B5 skips**, including the repaired extraction API test.
The final strengthened shell/triangle assertion was also checked separately.

The last complete broad run (`output/b1-backend-verified.log`) reports **221
cases, 6 failures, 28 errors and 4 skips**. It ran before the final extraction
endpoint correction: that one new failing extraction case was subsequently fixed
and passes in the final focused run. The other five failing cases and all 28
error case names occur in the recorded earlier baseline (missing examples and
stale expectations). The complete suite was not rerun after that final focused
correction; no all-green full-suite result is claimed. Do not claim the entire suite
is green.

## Next step

First correct CircularSections: remove the need for an authored compatibility
output and implement MT-authored mapping of a reusable single-section component
over stations. Preserve the working kernel proof and explicit public exports.
The detailed sequence is in the implementation handoff. Then capture the fixed
B1 reference in Rhino/GH and compare station measurements, bounds and loft
behavior. Resolve the smooth-versus-ruled distinction before claiming reference
equivalence. A smooth loft mode, arbitrary
axis curves/frames, and Fuselage migration remain subsequent geometry work.

General Map/Zip/grid/tree semantics, arbitrary structured records, list-valued
configuration parameters, arbitrary vector/frame constructors, per-output
visibility controls, graph-incremental evaluation, kernel-call cancellation and
large-port grouping and automatic extraction of typed value/list graphs are not implemented. Typed graph extraction is explicitly blocked so private result carriers cannot be exported as fake geometry; reusable typed classes are authored in MT, as VariablePipe demonstrates. Do not begin B2–B5 by describing them as
working because the catalogue contains declarations.

The review server is `http://127.0.0.1:3034/`. The implementation was prepared
from local base `6995ddc` on `codex/grasshopper-benchmarks`. This report describes
the implementation snapshot; use Git history and branch tracking for its
subsequent commit/publication status. No publishing-review workaround is
authorized.


Backend references: [OCCT ThruSections API](https://occt3d.com/dev/doc/refman/html/class_b_rep_offset_a_p_i___thru_sections.html)
and [the pinned OCP package](https://pypi.org/project/cadquery-ocp/7.9.3.1.1/).

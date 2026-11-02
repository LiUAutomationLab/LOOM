# MT ports and B1: implementation handoff and unresolved composition issue

2026-10-28 latest: read [MT_HIGH_LEVEL_MODELLING_IMPLEMENTATION.md](MT_HIGH_LEVEL_MODELLING_IMPLEMENTATION.md) and [GRASSHOPPER_MODELLING_BLUEPRINT.md](GRASSHOPPER_MODELLING_BLUEPRINT.md). Reusable operations are Standard Library MTs. Truss now accepts a Line baseline; the B2 root constructs it through LineAlongX. Declarative compositions explicitly use execution Dataflow; root loops stay in called Ordered MTs. Default Modelling view is compact, with source/trace actions in the operation inspector. Current geometry and source regressions pass (189 selected tests, three pending skips; 53 UI tests). Next: user review, then B3 structured results/transpose. Wing deferred; no publication.

2026-10-28 current handoff: read [MT_COLLECTION_LOGIC_IMPLEMENTATION.md](MT_COLLECTION_LOGIC_IMPLEMENTATION.md). Boolean/conditional semantics, twenty Collections MTs and expandable source control-flow graphs are implemented; Truss/Wall algorithms are unchanged. CollectionLogicProof is the manual test project. Selected regression: 180 tests with three pending B3–B5 skips; 51 UI tests passed. Next: inspect these graphs, then B3 structured results and transpose. The wing remains deferred; no push was performed.

Current handoff: [B2 Simple truss](B2_SIMPLE_TRUSS_IMPLEMENTATION.md).
Read the B2 report and B2_B5_TEST_GOALS.md before continuing. Next: B3 using the actual
B2SimpleTruss.library.Truss MT with explicit structured per-instance results. The wing remains deferred.
Earlier snapshots below are historical.

Current handoff: [StraightWallSolid](STRAIGHT_WALL_SOLID_IMPLEMENTATION.md).
Frame and wall now have independent executable reimplementations. The wall uses MT-authored corners,
typed ClosedProfile/Plane connections and a native capped extrusion. Next: ThreeSectionWingLoft.
Earlier status snapshots below are historical.

Current handoff: [readable loops and the independent frame implementation](RIBFRAME_COLLECTIONS_IMPLEMENTATION.md).
RibFrameCollections is implemented; StraightWallSolid and ThreeSectionWingLoft remain pending.
Generic Map uses explicit MT loops. Next benchmark: StraightWallSolid, with a real closed solid and measured volume.
The snapshots below are historical.

Project-separation update: [independent benchmark reimplementations](BENCHMARK_REIMPLEMENTATION_PLAN.md).
New project roots RibFrameCollections, StraightWallSolid and ThreeSectionWingLoft
are registered for newly authored models. The DescriptorReview originals remain
unchanged and have recorded comparison baselines. The frame is now implemented; the other two models are pending.

Latest implementation: [MT_SHARED_PARAMETERS_AND_COLLECTIONS_MATH.md](MT_SHARED_PARAMETERS_AND_COLLECTIONS_MATH.md).
Shared parameter controls now work across input instances, Configure and 3D; scalar math
is authored in Collections/Math; typed bind captures context for the existing generic Map.
LinearStations has no LegacyMap calls. Next: MT-declared record schemas, then generic
canvas creation. Earlier context-next statements below belong to preceding snapshots.

For the current local implementation, read [MT_GENERIC_MAP_CONFIGURATION.md](MT_GENERIC_MAP_CONFIGURATION.md)
and [MT_EXPLICIT_COLLECTIONS_RANGE.md](MT_EXPLICIT_COLLECTIONS_RANGE.md).
Map<T,R> now executes its MT comprehension with a typed single-call invoke;
geometry adapters own geometry construction. Configure supports typed list/record
defaults and static method selection. LegacyMap/Count remain explicitly elsewhere.
The older snapshots below do not describe this implementation or prove the full
language proposal complete. Immediate next work is typed callable context before
migrating LinearStations off LegacyMap.

Historical snapshot of commit `59673e2`. The 2026-10-26 correction replaces the
Python collection wrappers and authored output markers with MT computation and
mapped reusable MT calls. See [B1 MT-driven modelling](B1_MT_DRIVEN_MODELLING.md)
for current behaviour, evidence and remaining limitations. The findings below
describe the preceding implementation.

Prepared 2026-10-23 for branch `codex/grasshopper-benchmarks`.
Implementation started from local commit `6995ddc`. This document accompanies
the implementation snapshot; it does not claim that the architectural issue
below has been fixed.

## What has been built

- Explicit public class outputs, including named geometry exports. Child
  membership does not automatically export child results. VariablePipe exposes
  exactly `skin`, `stations`, `sections`, and `count`.
- Typed numeric scalar and ordered-list output contracts and value-port
  connections. Implemented types include Length, Angle, Integer, Real, Ratio,
  numeric lists, and the station/profile lists used by B1. Connections preserve
  source instance and port identities. Validation checks types, units, list
  matching, malformed addresses, declaration/runtime compatibility and cycles.
- Source projection for graph edits, including reconnection inside an expanded
  instance, save/reload, undo, and source selection with Windows line endings.
  MT files remain the durable authoring source. Canvas state is not a second
  persisted model.
- A compact B1 system view, an independently expandable operation pipeline,
  ordered output inspection, generated station selection, and linked Node/3D/MT
  source navigation. Generated station IDs retain their index across count
  changes; removed station selections are cleared.
- Ordered positions/radii, strict station pairing, station sorting, circular
  section data and an executable Open CASCADE loft backend.
- An actual open ruled shell and triangle-mesh preview. This is not a capped
  solid, a pipe with material wall thickness, or a smooth loft.
- Compatibility work: RectangleProfile2 now explicitly exports the corners and
  edges already consumed by existing models. RibFrameRectangles and its test
  fixture use declared ds rail aliases. Reuse, construction-between, extraction
  and serialization were adjusted to preserve public exports.

The reusable standard files added are LinearStations, StationPairs, SortStations,
ScaleLength, CircularSections, and LoftSurface. The user B1 files are:

- `model_library/User Library/GrasshopperBenchmarks/B1VariableThicknessPipe.mt`
- `model_library/User Library/GrasshopperBenchmarks/library/VariablePipe.mt`

Earlier named-output fixtures remain under `User Library/PortBenchmarks`.
See [the detailed build report](GRASSHOPPER_BUILD_PROGRESS.md) for the full file
inventory, capability boundaries, acceptance matrix and test evidence.

## The issue discovered by inspecting CircularSections.mt

The current file contains:

```mt
methodSignature {
  value List<Station> stations;
  output List<Profile> profiles;
}
geometry {
  frame CoordinateFrame localFrame {
    translation [0 m, 0 m, 0 m];
    rotation [0, 0, 0, 1];
    scale [1, 1, 1];
  }
  output GeometryCollection result { realization auto; }
  operation circularSections;
}
```

Two separate limitations are visible here.

### 1. An authored legacy geometry marker accompanies the real typed output

`profiles` is the public output declared in `methodSignature`. The
`GeometryCollection result` declaration is a legacy geometry-output marker used
by the catalogue/recipe path. It is not an additional intended public output.
Separately, the implementation synthesizes an internal `mtOutputs` assembly
adapter for typed/multiple results because the old recipe still expects an
`output_object_id`.

The distinction matters: the authored marker named `result` and the generated
adapter named `mtOutputs` are not the same declaration. Neither should be
mistaken for the public `List<Profile> profiles` result. Although the UI projects
the declared public ports, the authored MT still exposes a legacy implementation
detail and contains two inconsistent-looking output descriptions.

Earlier wording that the carrier was entirely absent from authored MT was too
broad. The generated adapter is internal, but the authored legacy marker is
still present in these typed primitive wrappers.

Simply deleting `output GeometryCollection result` is not a complete repair:
`kg2_methods.py::parse_mt` still uses the geometry output declarations when
determining method selectability. Signature-driven catalogue discovery and the
legacy recipe adaptation must be corrected together.

### 2. The higher-level operation is implemented in Python, not composed in MT

`operation circularSections` dispatches to the `circularSections` branch in
`mt_value_evaluator.py::ValueEvaluator.evaluate`. That branch iterates stations,
creates profile records/provenance and samples preview rings. It does not map
instances of the existing low-level circle MT over the station list.

The native loft is real: `geometry_backend.py` constructs Open CASCADE circle
wires from the resolved profile records and passes those wires to the kernel
loft operation. However, the existence of that BRep does not prove that the
higher-level collection behavior is authored as reusable MT composition.

LinearStations, StationPairs and SortStations also use registered Python
operations. This snapshot establishes executable contracts and a constrained
B1 pipeline; it does not yet establish a general MT-authored Map/Zip collection
language. VariablePipe does compose MT stages, but several stages are wrappers
around Python implementations.

## What remains true about the geometry proof

The architectural issue does not invalidate the measured kernel geometry.
For the fixed nominal case of 12 stations, length 10 m, base radius 0.5 m and
radius amplitude 0.15 m:

- Open CASCADE returns a valid, non-closed shell with 11 faces.
- The preview contains 4,407 vertices and 6,804 nondegenerate triangles.
- Kernel surface area is 31.483704719924475 m²; the independent frustum-area
  calculation gives 31.48370471992447 m².
- Kernel cross-sections at stations and intermediate positions match the
  expected centers/radii within the tested tolerance.
- Native BRep export, reload and validation pass.

`verify_b1.py` reproduces the nominal proof. Generated BReps, screenshots,
databases, test logs, installed packages and build output are local artifacts
excluded from Git; the scripts, requirements and tests are included.

## Immediate next engineering step

Correct the MT composition architecture before expanding to B2–B5:

1. Make public output discovery depend on the explicit typed signature, without
   requiring an authored fake geometry result. Keep any necessary old-recipe
   adapter entirely compiler-generated and distinguish it from public results.
2. Define and implement a bounded typed mapping construct in the MT parser,
   compiler and evaluator. It must preserve list order, element identity,
   provenance and strict matching while remaining derived from MT source.
3. Introduce a reusable single-section MT using the available point/plane/circle
   primitives, extending their typed result interfaces where necessary. Express
   CircularSections as a mapping of that MT over stations. The map syntax and
   this decomposition are future work, not currently supported MT syntax.
4. Keep the backend responsible for genuine low-level geometry construction and
   loft/tessellation. Avoid another B1-specific Python factory standing in for
   reusable MT composition.
5. Preserve the compact system view. Mapped element instances should be
   inspectable without requiring one default canvas node per section. Retain
   explicitly declared class exports and source-backed graph edits.
6. Add tests proving that the section composition is determined by MT, that no
   authored compatibility output is required, and that scalar/list connections,
   save/reload, stable IDs, kernel sections and preview still work.

After that correction, capture controlled Rhino/GH reference measurements and
resolve the smooth-versus-ruled loft distinction. Numerical GH equivalence is
still pending. General grids/trees, arbitrary axis frames, automatic extraction
of typed collection graphs and B2–B5 remain unsupported.

## Verification at this snapshot

- Final focused backend run: 50 cases, 46 passed and four intentional B2–B5
  skips. This includes B1 geometry, typed/named ports, HTTP source lifecycle,
  existing benchmark compatibility and the repaired extraction API test.
- UI projection/selection tests: 24 passed. Production Vite build passed with
  the existing bundle-size and upstream `use client` warnings.
- Desktop/mobile browser checks covered mesh framing, list-port reconnection,
  valid MT overrides, undo, count changes, selection cleanup and exact source
  navigation.
- Last complete broad run: 221 cases, 6 failures, 28 errors and four skips. It
  preceded the final extraction correction; that added failing extraction case
  was fixed and passes in the final focused run. The other failure/error case
  names occur in the recorded earlier baseline. No all-green full-suite result
  is claimed.

The eight benchmarks remain RibFrameRectangles, StraightWall, ThreeSectionWing,
and GH B1–B5. The three existing geometries retain their baselines; they have not
received the originally proposed major automation upgrades. ConceptAircraft,
Wing and Fuselage remain compatibility checks and separate MT files.

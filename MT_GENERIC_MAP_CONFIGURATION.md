# Executable generic MT Map and typed configuration

**Follow-up implementation:** [Shared parameters, Collections math and typed callable context](MT_SHARED_PARAMETERS_AND_COLLECTIONS_MATH.md) now adds the shared node/Configure/3D editor, moves math into Collections, and migrates LinearStations off LegacyMap. The unary-only/context-next limitations below describe the preceding snapshot.

2026-10-27. Local implementation on `codex/grasshopper-benchmarks`; no commit or push in this phase. This supersedes the concrete keyword-based mapping described in `MT_TYPED_MAP_IMPLEMENTATION.md`. It is a bounded implementation, not acceptance of the entire language proposal or completion of eight benchmarks.

## What changed

`Standard Library/Collections/Map.mt` is now an actual generic MT definition. Its collection strategy is written in MT:

```mt
MT Map<T, R> {
  descriptor { version "0.7"; usage Template; }
  methodSignature {
    value List<T> items source configuration.items;
    static Method<T, R> method source configuration.method;
    output List<R> results source collections.resultsOutput.value;
  }
  configuration {
    parameter List<T> items default [];
    parameter Method<T, R> method required;
  }
  collections {
    module Collections.Inputs.ListInput<T> itemsInput { value = inputs.items; };
    let List<R> results = [invoke(inputs.method, item) for item in collections.itemsInput.value];
    module Collections.Outputs.ListOutput<R> resultsOutput { value = collections.results; };
  }
}
```

There is no `operation orderedMap`, `operation collectionMap`, or `map` statement in this definition. `invoke` performs one checked MT call; the comprehension in MT supplies traversal, ordering and gathering. Changing that comprehension changes both Station→Profile and Integer→Point behavior in tests. Python implements expression evaluation, type substitution, call validation and geometry primitives. It does not choose the mapping's geometric model or collection strategy.

The callable contract currently requires exactly one public input named `item` and one public output named `result`. Explicit adapters provide this contract. `Geometry/05Profiles/StationToProfile.mt` accepts a Station and instantiates `CircularSection` in its **geometry** section. CircularSection still constructs PointXYZ → PlaneThroughPointNormal → CircleProfile. `Geometry/02Points/IndexToPoint.mt` instantiates PointXYZ in geometry and proves the same Map works with unrelated types.

`Collections/Maps/MapStationsToProfiles.mt` now instantiates `Collections.Map<Station,Profile>` and actual I/O MTs. `CircularSections.mt` uses this wrapper. Direct geometric construction in collections is rejected by validation for the supported geometric module contracts.

## Configuration and source persistence

Inputs/defaults/required state are declared in `configuration {}`. `methodSignature` exports selected parameters using `source configuration.*`. Caller bindings override defaults; a required input can remain honestly unresolved when inspecting a definition. Private configuration such as IndexToPoint spacing and StationToProfileWide radiusScale remains authored in MT.

Configure now provides MT-expression editors for supported lists and records, a filtered static-method selector, and required-binding controls. Expressions use MT units, not JSON. Static method ports are visible but cannot receive runtime data wires. Generic base definitions remain inspectable; their symbolic fields are disabled until specialized. Existing numeric configuration controls remain.

```mermaid
flowchart LR
  Saved[Saved MT] --> Draft[Current MT draft]
  Configure[Configure / instance bindings] --> Draft
  Draft --> Compiler[Parse and type-check]
  Compiler --> Graph[Derived module graph]
  Compiler --> Runtime[Generic expression evaluator]
  Runtime --> Adapter[MT geometry adapter]
  Adapter --> Backend[Geometry primitives / Open CASCADE]
  Backend --> Preview[Derived 3D preview]
  Draft -->|Explicit Save, content hash checked| Saved
  Saved --> Callers[Other models and library callers]
  Saved --> Index[Derived SQLite/KG index]
```

A draft of a dependency does not silently alter other models. Save it before reopening a caller to propagate its effect. Tests verify this using copied temporary libraries, avoiding saved demonstration edits to the installed library.

## Node modeller behavior

Canvas component nodes represent actual module instances: concrete/generic ListInput, Map, ListOutput, or geometry adapters. Class signatures are separate metadata panels. The comprehension remains an editable MT implementation rather than a fabricated component node. Its execution has per-item provenance and call traces. Existing instance bindings and compatible value connections edit source. A new generic-instance creation UI is not implemented; create/specialize new generic calls in MT source.

Geometry and collections graph headers reflect their actual section. Static Method ports are labeled static and have no runtime connection handle. Configure edits produce a modified MT draft; normal Save persists it.

## Evidence and implementation entry points

| Concern | Code and tests |
|---|---|
| Generic headers/types and required/default parameters | `mt_descriptor.Parser`, `kg2_methods`, `mt_types.instantiate`, `mt_composites.method_class` |
| Typed one-call invoke, ordered traversal, overrides | `mt_compute.ComputeRuntime`, `mt_iteration`; `tests/test_generic_map_configuration.py` |
| Source spans and Configure API | `studio_configuration.edit_configuration`, `parameter_default_span`; `/api/library/configuration`; `TypedConfiguration.jsx` |
| Actual source-backed instances and static ports | `mt_body_graph`, `MTBodyGraph.jsx`, `mtInstanceGraph.js`; UI helper tests |
| Saved dependency drives real B1 geometry | `test_saved_configuration_method_changes_actual_b1_kernel_geometry`; saved adapter change doubles section radii, changes analytic/native shell area, and passes independent Open CASCADE section-cut radius check |
| Exact 3D HTTP payload | `test_configure_http_draft_save_reopen` sends draft source, geometry and recipe to `/api/library/evaluate`, then saves/reopens |
| SQLite generic constructor and selected method resolution | `tests/test_authored_map.py`; `mt_index_extract`, `mt_knowledge` |

The selected regression run covered 117 Python tests: 113 passed, four B2–B5 tests skipped. All 38 selected UI helper tests passed; production UI build passed (existing large-bundle warning). Logs: `output/generic-map-config-tests-final.log`, `output/generic-map-config-ui-tests.log`, `output/generic-map-config-build.log`. A subsequent browser check caught missing role metadata on generated preview objects, fixed in `studio_library_workspace`; the exact request is now covered by the focused Map/configuration regression. Required numeric input inspection also has a regression assertion. This is not a claim that every repository test passes; the wider knowledge suite has pre-existing missing-fixture/stale-count issues.

After both corrections, the full selected 117-test regression was rerun and passed with the same four skips; the ten-test Map/configuration suite also passed separately (`output/generic-map-config-preview-regression.log`). The final UI build passed. Symbolic/non-numeric graph inputs no longer get numeric controls. Browser verification confirmed: selecting the alternate method changes the MT default and renders three wider circles; editing the list renders two circles; incompatible angle/length input is rejected; the generic Map definition opens from its actual instance; IntegerPointMapExample renders three points; B1 renders the valid six-face native shell. Demo changes were undone without saving. Screenshots: `output/generic-map-wide-preview.png`, `output/generic-map-two-profile-preview.png`, `output/generic-map-b1-native-preview.png`.

B1 remains a real **open ruled shell through coaxial circular sections**. Baseline is six valid faces, area approximately 63.3377362876 m². It is not a solid, wall-thickness pipe, smooth loft, or Rhino/GH numerical-equivalence proof. B2–B5 remain unimplemented. The benchmark set remains RibFrameRectangles, StraightWall, ThreeSectionWing, plus five Grasshopper benchmarks. The new Map examples are small language proofs, not extra benchmarks.

## Explicit limits and immediate next step

- Unary item/result methods only. No per-instance captured context or partially bound methods yet.
- Existing named record schemas remain interpreter-defined. Arbitrary MT-authored record schemas and nested list ports are unsupported.
- Legacy collection specialization remains in `Collections/LegacyMap.mt` and `Collections/Count.mt`; LinearStations explicitly uses LegacyMap. There is no silent fallback from new Map to legacy specialization. The legacy toolbar/editor is labeled accordingly.
- Generic instance creation/type-argument editing still requires source; existing instance bindings and typed configuration are editable in the modeller.
- A comprehension is source-authored implementation, not a separately instantiated MT node. I/O and Map nodes are actual MT instances.

The immediate next step, after user verification, is a typed bound-method/context contract authored in MT. That is needed to migrate LinearStations, whose existing mapping captures outer parameters, without moving its modelling intent into Python or inventing another special-case factory. Then migrate the remaining LegacyMap callers and retire the legacy creation path only when equivalent source/geometry tests pass.

## What to test manually

1. On `http://127.0.0.1:3033/`, open StationProfileMapExample → Node modeller → Configure. The stations list and method selector come from configuration declarations. Select StationToProfileWide; Source must show the changed MT default and 3D must show circles with radii 2, 3, 1.5 m. Undo to restore the installed example.
2. Change the stations expression to two valid records and apply. Node values and 3D must contain two profiles in that order. Invalid units/zero normals/negative radii must produce an error. Undo after checking. Save only if you intend to retain the changed model.
3. Open MapStationsToProfiles: it contains the actual Map<Station,Profile> instance. Open Map.mt: it contains actual ListInput<T>/ListOutput<R> instances plus its scripted comprehension. Open StationToProfile: CircularSection is in geometry; opening CircularSection reveals its three geometric modules.
4. Open IntegerPointMapExample: the same Map<Integer,Point> produces ordered points at X=3,1,4 m. Open B1VariableThicknessPipe: inspect the valid six-face shell in 3D. For a dependency-persistence check, save a deliberate adapter configuration change, reopen B1, compare geometry, then restore/save the original source.

No publishing was attempted. All changes remain local and uncommitted.

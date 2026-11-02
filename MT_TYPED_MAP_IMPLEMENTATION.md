# MT-authored Station-to-Profile mapping

**Superseded 2026-10-27:** this document records the earlier keyword-based implementation, not current behavior. See [Executable generic MT Map and typed configuration](MT_GENERIC_MAP_CONFIGURATION.md). Current Map is an actual `Map<T,R>` MT with a comprehension and single-call `invoke`; geometry construction lives in geometry adapters, and inputs/defaults are declared in configuration.

Implemented locally on `codex/grasshopper-benchmarks`. This is the agreed concrete typed mapping proof. It does not replace the legacy generic Collections.Map implementation everywhere or implement a general callable type system.

## Actual MT files

New library definitions:

* `model_library/Standard Library/Collections/Inputs/StationListInput.mt`
* `model_library/Standard Library/Collections/Outputs/ProfileListOutput.mt`
* `model_library/Standard Library/Collections/Maps/MapStationsToProfiles.mt`

`model_library/Standard Library/Geometry/05Profiles/CircularSections.mt` now composes those classes. Its public contract remains `stations: List<Station>` → `profiles: List<Profile>`.

New executable example: `model_library/User Library/GrasshopperBenchmarks/StationProfileMapExample.mt`. It declares three station records in MT, calls the typed mapper, and exports the three profiles. This is a small mapping proof, not a ninth benchmark.

The mapper contains the actual algorithm:

```mt
collections {
  module Collections.Inputs.StationListInput itemsInput {
    value = inputs.items;
  };
  map Geometry.Profiles.CircularSection sections over collections.itemsInput.value as station {
    position = station.position;
    radius = station.radius;
    nx = station.normal[0];
    ny = station.normal[1];
    nz = station.normal[2];
  };
  let List<Profile> profiles = [section.profile for section in collections.sections];
  module Collections.Outputs.ProfileListOutput resultsOutput {
    value = collections.profiles;
  };
}
```

Its signature explicitly declares `output List<Profile> results source collections.resultsOutput.value;`. The selected method, sequence, per-item bindings, gathered field and public result name all live in MT. There is no MapStationsToProfiles Python operation or model-name dispatch.

The `map` statement is a language construct that instantiates the named MT once per ordered item. Python's generic interpreter already executes these AST statements; Collections now accepts the same construct. The small interpreter changes preserve the Collections scope in instance paths and validate repeated-call contracts even for an empty list. New `mt_iteration.py` implements expression and method-contract type checking, not a station/profile modelling algorithm.

## Node modeller behavior

The mapper canvas shows its actual StationListInput instance, a repeated CircularSection declaration, and its actual ProfileListOutput instance. The repeated declaration opens the real CircularSection MT, whose PointXYZ, PlaneThroughPointNormal and CircleProfile composition remains available in the existing geometry modeller.

CircularSection's method ports retain their declared per-item types: position/radius are Length, normals are Real, and profile is Profile. The ordered List<Station> connection targets a separately labelled repetition control, not an invented method input named items. A per-item Profile does not masquerade as a List<Profile> wire; the MT comprehension explicitly collects it.

Edit repeated instance bindings edits the real map statement's sequence and arguments. The same source-span API handles ordinary module bindings. Changing a compatible sequence connection patches the `over` expression. Invalid units, item fields, scalar/list mismatches, and backward dependencies are rejected. Creation/removal of declarations, changing the repeated class/variable, and arbitrary per-item graph expansion still require source editing.

The mapper is an unbound template when opened by itself: items must come from a caller. Its warning is not a successful geometry result. StationProfileMapExample supplies actual inputs. Its mapped node exposes a trace of 15 actual MT calls, including three CircularSection calls and their nine point/plane/circle calls. Repetitions are grouped on the canvas rather than expanded into individual per-item graphs.

## Source and evaluation flow

```mermaid
flowchart LR
  S[Saved MT dependencies] --> D[Working MT source]
  D --> A[Parsed scoped MT body]
  A --> G[Nodes: actual method and I/O declarations]
  A --> R[Generic ordered MT invocation]
  G -->|Sequence or argument edit| D
  D -->|Explicit Save| S
  R --> P[Ordered Profile list]
  P --> V[3D circle preview]
  P --> L[Existing native LoftSurface backend]
  L --> M[Validated Open CASCADE shell and mesh]
```

An unsaved change to the mapper stays in that file's draft. Other callers continue to use the saved dependency until explicit Save. Tests save the dependency in a temporary library, rebuild a fresh catalogue, and reopen both the small example and B1. No canvas model is saved separately.

Public B1 MT outputs remain unchanged. Generated preview addresses now refer to CircularSections' public profiles output rather than the former nested legacy Map adapter. B1 tests were updated to check the new canonical addresses and source provenance.

## Evidence and acceptance results

| Criterion | Result | Evidence |
| --- | --- | --- |
| Method choice, iteration and binding logic authored in MT | Pass | MapStationsToProfiles.mt; unrelated PointXYZ iteration test uses the same language/interpreter |
| Fixed explicitly declared public output | Pass | Only results: List<Profile>; adding a child debug output does not alter the mapper contract or catalogue |
| Real MT I/O and repeated method correspondence | Pass | Graph class paths, signature ports, declaration source mappings and runtime call trace assertions |
| Ordered, empty and singleton mapping | Pass | Input order retained without sorting/broadcast; zero items invokes CircularSection zero times |
| Typed binding and sequence editing | Pass | Source-span/comment preservation; meaningful sequence reorder; incompatible units/fields rejected even when empty/unbound |
| Save/reopen from MT only | Pass | Temporary-library tests through Python and HTTP routes |
| Native B1 loft unchanged at baseline | Pass | Valid six-face open ruled shell; area 63.33773628762535 m² |
| MT-only edit changes real backend geometry | Pass | Double radius in the map binding; kernel area checked against independent frustum formula, with a native section at X=5 confirming radius |
| Actual 3D previews | Pass | Browser: three circular profiles in StationProfileMapExample and B1's kernel shell |
| Scoped SQLite indexing | Pass | MappedModule and item variable stored under collections; radius binding resolves to its lexical station variable and selected class links to Standard Library |
| General generic Map replacement / arbitrary callable types | Not implemented | Legacy Collections.Map remains in LinearStations and other existing callers |

The selected regression command ran **107 tests: 103 passed, four intentional B2–B5 skips**:

```text
python -B -m unittest tests.test_authored_map tests.test_range_mt tests.test_mt_compute tests.test_library_language tests.test_collection_components tests.test_b1_geometry tests.test_named_outputs tests.test_recipe_contract tests.test_concept_aircraft tests.test_benchmark_baseline
```

Evidence: `output/authored-map-tests-final.log`. Three focused source-sequence/SQLite checks also passed after the final indexing/serializer changes: `output/authored-map-last-check.log`.

All **37 selected UI helper tests** passed (`output/authored-map-ui-tests.log`). Production UI build passed with existing bundle-size/upstream warnings (`output/authored-map-build.log`).

A broader audit including the existing knowledge suite also exposed seven knowledge-test fixture/count failures: missing User Library/Examples and house files/project entries, and a stale expected Standard Library count of 59 versus the current 84. Its log is retained in `output/authored-map-broad-audit.log`; it also contains the three B1 expectations that were subsequently updated and passed in the selected regression run. The entire repository suite is not claimed green. The new scoped SQLite mapping test passes independently of those obsolete fixture assumptions.

Browser checks confirmed an invalid `90 deg` radius produces a type error, a valid `station.radius * 2` edit appears in the MT draft, and the per-item definition button opens CircularSection. That test draft was restored to the saved binding without saving altered radii into the real library.

## What to test

1. Refresh Studio at port 3033. Open StationProfileMapExample. Its three station positions are 0, 2 and 5 m; radii are 1, 1.5 and 0.75 m. In Node modeller, expand mapped's MT calls; in 3D, expect three circles.
2. Open MapStationsToProfiles. Expect actual itemsInput and resultsOutput instances plus the repeated CircularSection declaration. The signature has one public results list. The template's unbound-input warning is expected until called.
3. Open the repeated method's definition. Confirm the actual center, plane and circle MT composition.
4. In the repeated binding editor, try radius `90 deg`: expect rejection. Change it to `station.radius * 2`: Source must show that exact per-item binding. Unsaved changes must not change a freshly reopened caller.
5. In a project/library copy, save the changed mapper and reopen StationProfileMapExample and B1. Expect doubled circle radii and a changed valid native loft. Restore `station.radius` afterward. Save/reopen is required for a dependency-file change to affect another caller.
6. Use the sequence editor to change order explicitly; verify the profile order follows it. This mapper does not sort stations. B1's existing sorting stage remains separate.

## Remaining work and immediate next step

The concrete Station/Profile map is implemented. General callable type parameters and MT-authored record schemas remain unsupported; Station/Profile schemas are still interpreter contracts. Legacy generic Map/Count still use compiler specialization elsewhere. Adding a new child result does not change this typed mapper's explicit public output.

No new claim is made for capped solids, wall thickness, booleans, other Grasshopper benchmarks, or full per-item canvas editing. The native B1 result remains an open ruled shell.

The immediate next step after this proof is accepted is to migrate LinearStations' remaining scalar legacy Map stages to the same MT-authored iteration pattern, preserving its explicit I/O and proving its distribution laws through B1. General-purpose Map typing should follow those concrete proofs.

All changes remain local and uncommitted. No push was attempted.

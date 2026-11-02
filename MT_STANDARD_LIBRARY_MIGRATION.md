# Standard Library structure migration — historical split-body checkpoint

**Superseded on 2026-10-29:** all 103 executable-form definitions now use one
`algorithm` body. See [the current implementation](MT_UNIFIED_ALGORITHM.md).
This report preserves the earlier migration evidence; its `expressions`/`primitive`
examples describe the prior checkpoint. The 32 non-executable definitions remain unchanged.

2026-10-28, local `codex/grasshopper-benchmarks`.

**All 135 production Standard Library MT files now use the common structure.**
This replaces the earlier six-fixture prototype. The 30 User Library MT files
were outside this migration; their contents and saved diagram annotations are
checked against the hashes captured before work began. No commit or push was
performed. ThreeSectionWingLoft remains paused.

## What changed

| Role | Files | Current sections |
|---|---:|---|
| Mathematical/collection expressions | 37 | `configuration`, `expressions`; execution Dataflow |
| Compositions | 20 | `configuration`, `components`, `expressions`; execution Dataflow |
| Ordered algorithms | 13 | `configuration`, `algorithm`; execution Ordered |
| Native/compatibility primitives | 33 | `configuration` where applicable, `primitive`, explicit arguments |
| Interfaces | 16 | explicit role Interface, `contract` |
| Engineering/analysis declarations | 16 | explicit role Declaration; existing domain sections retained |

The engineering StructuralAttachmentInterface is now correctly counted as an
interface. The initial inventory classified it among the domain declarations.
There are no remaining top-level `geometry`, `geometryObjects`, `geometryMethods`
or `collections` sections in the Standard Library. Existing User Library syntax
remains readable. Library folders retain their existing paths and class names.

Public input/output names and types, geometry-input cardinalities, existing
defaults/domains, ParameterInput editor roles, natural-language documentation,
and saved diagram positions were preserved. Missing public parameter sources
now point explicitly to configuration. Optional primitive inputs use
`parameter ... optional;`, preserving absence without inventing a default.
Twenty-three definitions also received missing natural-language summaries.

### Representative actual files

- [MultiplyInteger](<model_library/Standard Library/Collections/Math/MultiplyInteger.mt>)
  keeps arithmetic in its MT `expressions` implementation.
- [Range](<model_library/Standard Library/Collections/Range.mt>) separates its six
  actual component declarations from their input bindings. Input/output adapters
  remain actual MT calls, including their parameter-editor metadata.
- [Map](<model_library/Standard Library/Collections/Map.mt>) owns traversal,
  invocation and ordered accumulation in its MT `algorithm`.
- [MovePoints](<model_library/Standard Library/Geometry/02Points/MovePoints.mt>)
  declares actual PointOffset instances in local components/expression groups
  inside its loop.
- [CircularSection](<model_library/Standard Library/Geometry/05Profiles/CircularSection.mt>)
  declares PointXYZ, PlaneThroughPointNormal and CircleProfile separately. Its
  graph has those three component nodes and labelled class boundaries.
- [PointXYZ](<model_library/Standard Library/Geometry/02Points/PointXYZ.mt>)
  and [Sphere](<model_library/Standard Library/Geometry/06Solids/Sphere.mt>)
  explicitly route arguments to their existing native operations.
- [RectangleProfile2](<model_library/Standard Library/Geometry/05Profiles/RectangleProfile2.mt>)
  has a `declarations` section for its profile record, eight real MT component
  declarations, property/input expressions and constraints. Its four-point,
  four-line preview remains available. Its profile description is not a native
  planar face; that limitation stays visible.
- [CurveInterface](<model_library/Standard Library/Geometry/01Interfaces/CurveInterface.mt>)
  uses a `contract` section. [Engineering Fuselage](<model_library/Standard Library/Engineering/02Aircraft/Fuselage.mt>)
  retains its descriptive engineering configuration, relationships and ports;
  it does not become an executable analysis or geometry method.

## Execution and node authoring

Components are actual declared MT instances. Scripted expressions remain source
expressions. Class/loop boundaries are explicitly labelled language boundaries.
The node graph and SQLite/KG are projections of MT source.

Canonical collection/geometry compositions now use the same source-backed graph
and binding editor. Local component groups inside algorithms retain source spans
and lexical scope. The rectangle's declared-object composition uses the existing
composite compiler and a source-backed eight-component graph. Its derived
identity frame is an adapter required by the legacy geometry IR; it adds no
positioning law or authored canvas component.

Binding edits patch the `expressions` section; scripts patch their actual source
spans; dragging writes MT diagram annotations. Save/reload reconstructs the same
graph without browser-owned model state. Recipe rewrites of canonical bodies are
rejected with a specific diagnostic instead of silently discarding their sections.
The migration also remaps existing body-node layout keys when their namespace
changes; it preserves their coordinates and retains unrelated annotation keys.

The Python changes implement parsing, type checking, argument routing, indexing,
source patches and execution of language constructs. Existing native geometry
operations remain in the backend. Station laws, arithmetic, loops, method
selection and component wiring remain in MT.

## Compatibility issues fixed during migration

- Saved files and drafts previously used different newline/comment handling
  when creating AST offsets. Catalogue parsing now retains exact source widths
  and CRLF offsets; content hashes use the actual source.
- An explicitly mapped primary composite output could introduce a relationship
  from a profile to itself. That alias is now omitted; the explicit export
  remains available.
- The legacy preview selected Arc alphabetically for a generic Curve output.
  It now retains the declared general geometry type.
- Existing collection functions `zipStrict`, `enumerate`, `distinct` and `sortBy`
  now have corresponding static type rules, including typed tuple indexing.
  Their existing runtime behavior is retained.
- Optional configuration values remain optional when a configured default is
  cleared. Plane selections can be configured and checked without pretending
  they are numeric parameters.
- The older frame regression was coupled to an edited wall that made a reused
  rectangle degenerate. The frame calculation is tested independently, and
  the degenerate rectangle still has a rejection test.
- The renamed-composite fixture now changes its full qualified identity along
  with its name/path. Missing old example paths were replaced with current
  ConceptAircraft template paths in the geometry regression.

CrossSectionGenerator previously exported a plane through an undeclared
`geometry.transformedPlane` source. It now declares a native result name. Its
operation remains definition-only; no transformed plane is fabricated.

## Capability limits

Syntax normalization preserves capability declarations: 16 callable methods
remain definition-only and three remain partial. Five primitives require the
native geometry backend; 72 catalogue entries are compositions whose execution
depends on their body/callees. LegacyMap and Count retain their explicit
compatibility specialization protocol.
RectangleProfile2 retains the legacy composite geometry adapter and is still
unavailable as a typed Map callable. Normalizing its source does not remove
that execution boundary.

B1 still uses its bounded native circular-profile loft and is verified as an
open ruled shell. B2 retains the straight-baseline truss/native-sphere slice.
RibFrameCollections and StraightWallSolid retain their existing implementations.
This migration adds no general NURBS loft, Boolean kernel operations, Modelica
equation solver, nested-list ports or B3–B5 capabilities. Engineering formulas,
mock analysis requests and interface placeholders remain descriptive contracts.

## Verification evidence

- [Migration tests](tests/test_standard_library_migration.py) validate all 135
  roles, public contracts/defaults/metadata, representative old/new values and
  native geometry, idempotence, layout-key remapping, source edits, CRLF/comment
  preservation, save/reload, SQLite binding resolution, optional parameters and
  declared-object component editing.
- The pre-migration Standard Library is stored in
  `tests/fixtures/standard_library_pre_structure.zip` as regression data. Studio
  never loads that archive as a second library.
- `library_structure_inventory.py` regenerates the full per-file
  [inventory](MT_LIBRARY_STRUCTURE_INVENTORY.md), including hashes and dependency
  order. `migrate_standard_library.py` supports a dry run and validates the
  prospective catalogue and typed bodies before writing any changes.
- The 107 affected Map/collection/parameter/B1/HTTP regressions pass in
  `output/standard-migration-adapted-tests.log`.
- The all-library sweep validates every saved Standard Library workspace and
  recipe, alongside catalogue/structure checks; see
  `output/standard-migration-all-library-tests.log`.
- The 56 relevant frontend helper tests pass, and the production frontend build
  succeeds. The wider browser-script run is not green: it includes missing old
  example fixtures and environment-specific browser/server expectations.
- An isolated comparison ran the same 104 older workflow tests with the old and
  migrated Standard Library, using identical current code. Both runs have the
  same 45 failing test IDs (9 failures, 36 errors), with no added failing IDs.
  These include missing user example projects and existing reuse/chat/index
  fixture mismatches. See `output/standard-migration-workflow-comparison.json`.
  This comparison does not establish that those workflows work; it separates
  their remaining failures from the MT source migration.
- Browser verification: the saved CircularSection displays three connected MT
  components and renders its circle. Dragging a component produces an MT layout
  annotation; the temporary move was undone without saving. B1 still renders a
  real Open CASCADE shell with ordered circular sections.

The final complete suite ran **399 tests: 350 passed, 9 failed, 37 errored and
3 were skipped**. All 46 failing/error test IDs are the 45 IDs in the isolated
workflow comparison plus a Bookshelf test whose User Library example is absent
from both copies. See `output/standard-migration-final-tests.log`. The isolated
comparison holds current code fixed and changes only the Standard Library MT
sources; it does not establish a historical baseline for every Python change.
The repository-wide suite is not wholly green. Neither catalogue presence nor
passing source-structure checks proves every declared geometry/analysis
operation executable.

## What to check in Studio

1. Reload **CircularSection**. In Source, inspect `components` and `expressions`.
   In Nodes, inspect the three real MT calls and their connecting ports. In 3D,
   inspect the circle. Move a node, inspect the generated annotation, save and
   reload if you want to keep that placement.
2. Open **Range**. Change count in Configure and through its countInput node.
   Both edits should change `configuration.count` and the same ordered output.
3. Open **Map** and **MovePoints**. Inspect the algorithm and expand a loop body.
   Map's invocation remains code; MovePoints contains a real PointOffset instance.
4. Open **StationProfileMapExample**. Switch its configured method to
   StationToProfileWide; the three profile radii should change through MT.
5. Open **B1VariableThicknessPipe**. Change station count and radius, inspect the
   loft input order, native face count and bounds, then save/reload your changes.
6. Open **RectangleProfile2**. Inspect its eight component nodes and the profile
   record in Source. Its preview is four edges; its descriptive-profile warning
   remains intentional.

The immediate next step is to check these migrated authoring flows, then repair
the older workflow/fixture failures, especially reuse/chat/index expectations.
B3's structured collections and repeated truss component follow that check and
repair pass. Migration completion does not hide those remaining failures.

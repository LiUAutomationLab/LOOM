# Collections and Geometry: common MT language and sanity audit

Current structure inventory and migration contract:
[MT_LIBRARY_STRUCTURE_CONTRACT.md](MT_LIBRARY_STRUCTURE_CONTRACT.md). A successful
legacy syntax audit is not evidence that the library uses the new section layout.
All 135 Standard Library MTs have subsequently been migrated; see
[the production migration report](MT_STANDARD_LIBRARY_MIGRATION.md).

Historical audit of the initial 49-file normalization. The subsequent library-component
revision adds Collections.Map, Range, Count and Math definitions, and replaces the
read-only LinearStations/CircularSections graphs with editable ordinary module calls.
That expanded audit covered 59 Collections/Geometry/Math files with zero errors.
The 2026-10-28 compatibility run covers 118 files; see the structure contract
linked above for its evidence and limits.
See [MT_COLLECTION_COMPONENTS.md](MT_COLLECTION_COMPONENTS.md) for component behaviour,
tests and the remaining source-only expression boundary. Counts and UI observations
below describe the earlier audit snapshot.

2026-10-26. Local branch `codex/grasshopper-benchmarks`.

## Result and scope

All **49 MT files** under Standard Library/Collections and Standard Library/Geometry
were inspected by parser, signature, input-reference, class-reference and output checks.
There are 15 interface data contracts and 34 methods/compositions. The reproducible
check is `python library_language_audit.py`; it reports **zero language errors**.
This does not mean all geometry operations execute.

The preceding B1 revision introduced an opaque `compute` container and a separate
module-call route. That was inconsistent with ordinary MT composition. The library
now uses one geometry-body grammar. Earlier `compute` drafts remain readable for
compatibility, but no file in these two libraries uses that wrapper.

## Common authoring rules

- `methodSignature` is the public input/output contract. Geometry-block output
  markers and primitive interface-plumbing duplicates have been removed.
- `geometry` contains `module`, `let`, `map`, `check`, objects/frames and bindings.
  Ordinary module calls create actual method instances. Named output references
  use `geometry.instance.port`; primary-output shorthand remains readable.
- A primitive declares its backend operation and routes declared inputs through
  `arguments`. Arguments are parsed, not silently skipped. Supported intrinsic
  routes are checked; extra modelling expressions belong on module inputs or in
  `let` declarations. A modified native argument cannot be silently ignored.
- `inputs.name` refers to a formal signature input. Configuration sources supply
  defaults for standalone editing. The same bindings work when the class is called
  or mapped. Dimensional literals written by Node use explicit m/rad units.
- Public outputs use explicit `output` declarations. RectangleProfile2's eight
  previous `expose` aliases and CrossSectionGenerator's plane export are now
  declared outputs. A real primary geometry output remains the compatibility
  root when present; internal implementation members remain private otherwise.
- Ordered collections use typed expressions, strict zip, record comprehensions,
  explicit sorting/checks and `map`. Lists are not implicitly broadcast or repeated.
- Interface files remain data-contract definitions, not geometry-producing nodes.
  Their field declarations are parsed and checked; malformed field syntax is
  rejected rather than skipped.
  Existing descriptor/object-first source remains readable; the library's reusable
  rectangle now uses the same direct module-call notation as CircularSection.

TwoPointLine and CircularSection therefore have the same enclosing MT language.
TwoPointLine selects one primitive operation. CircularSection composes three
methods directly inside geometry; it needs no operation factory or compute wrapper.

## CircularSection correction

Opening CircularSection now compiles an editable recipe with these three methods:

```text
PointXYZ center.point --------------------> CircleProfile circle.centerPoint
              |                                      ^
              +--> PlaneThroughPointNormal plane.plane+
```

The actual edges are center.point -> plane.point, center.point -> circle.centerPoint,
and plane.plane -> circle.plane. The compiler emits method instances and named port
connections, not three display-only boxes. The class exports only `profile`.
Default position, radius and normal inputs are authored as configuration values.

A tested Node radius edit projects back to the module binding in CircularSection.mt.
After saving that MT and reloading B1, all mapped circles use the edited definition
and the native kernel mesh changes. Explicit output addresses and length units
survive projection and save/reload. Invalid circle/plane relationships are rejected
on both the editable recipe path and mapped execution path.

## Expressions, maps and the Node view

Collections and CircularSections expose a graph derived from the **same executable
body AST** used by the interpreter. It includes expressions, ordinary calls, map
calls, public inputs/outputs and dependency wires, even when template inputs are
unbound. A source button locates each authored statement. This graph owns no model
state and is regenerated from MT.

Important boundary: expression/map body editing is currently **in MT Source**.
That definition graph is explicitly read-only. CircularSection's three ordinary
methods use the existing editable Node recipe path. Arbitrary canvas authoring of
map bodies is not claimed.

## Contradictions corrected and limitations retained

- Removed pseudo `collect(..., i = 1..count(...))` from skipped primitive argument
  blocks. Cardinality inputs already carry ordered collections; routes now name
  those inputs directly. GuidedLoft no longer duplicates an implicit plane list
  outside its signature; supplied profiles carry their geometry. It remains
  definition-only.
- GuideCurve's old interface-only forwarding looked like a composition without an
  executable implementation. It is now explicitly a definition-only primitive
  declaration, not an executable spline claim.
- Catalogue availability is separate from execution support. The catalogue, Node
  inspector and KG share the supported/partial/backend-required/definition-only
  classification. Boolean, extrusion, projection, guided loft and several other
  operations remain unimplemented; no geometry backend is invented for them.
- SplineCurve remains a constrained two-endpoint preview. ClosedProfile remains a
  boundary representation without a face kernel. CircleProfile resolves analytic
  circle data/preview; the loft boundary constructs native circle wires.
- RectangleProfile2 retains its point/edge geometry and explicit public exports;
  its standalone profile region can still be descriptive. No planar face is claimed.
- The mapped primitive bridge is still bounded to the previously documented set.
  Direct ordinary module compositions such as CircularSection are callable by map;
  arbitrary legacy object/property composites are not all supported by that bridge.
- Compute/body definitions require identity local frames; positioning belongs in
  method inputs. B1 remains an open ruled circular-profile shell by default.
  General surface/solid coverage and numerical Rhino/GH comparison remain pending.

## File-by-file inventory

Support is a capability classification, not a claim that a particular unbound
instance has evaluated successfully. Composition support depends on its callees.

| MT file | Role | Execution support |
|---|---|---|
| [Collections/LinearStations.mt](<model_library/Standard Library/Collections/LinearStations.mt>) | expression/map body | composition |
| [Collections/ScaleLength.mt](<model_library/Standard Library/Collections/ScaleLength.mt>) | expression/map body | composition |
| [Collections/SortStations.mt](<model_library/Standard Library/Collections/SortStations.mt>) | expression/map body | composition |
| [Collections/StationPairs.mt](<model_library/Standard Library/Collections/StationPairs.mt>) | expression/map body | composition |
| [Geometry/01Interfaces/CurveInterface.mt](<model_library/Standard Library/Geometry/01Interfaces/CurveInterface.mt>) | interface | interface |
| [Geometry/01Interfaces/CurveSetInterface.mt](<model_library/Standard Library/Geometry/01Interfaces/CurveSetInterface.mt>) | interface | interface |
| [Geometry/01Interfaces/GeometrySetInterface.mt](<model_library/Standard Library/Geometry/01Interfaces/GeometrySetInterface.mt>) | interface | interface |
| [Geometry/01Interfaces/PlaneInterface.mt](<model_library/Standard Library/Geometry/01Interfaces/PlaneInterface.mt>) | interface | interface |
| [Geometry/01Interfaces/PointInterface.mt](<model_library/Standard Library/Geometry/01Interfaces/PointInterface.mt>) | interface | interface |
| [Geometry/01Interfaces/PointPairInterface.mt](<model_library/Standard Library/Geometry/01Interfaces/PointPairInterface.mt>) | interface | interface |
| [Geometry/01Interfaces/PointPlaneInterface.mt](<model_library/Standard Library/Geometry/01Interfaces/PointPlaneInterface.mt>) | interface | interface |
| [Geometry/01Interfaces/PointSetInterface.mt](<model_library/Standard Library/Geometry/01Interfaces/PointSetInterface.mt>) | interface | interface |
| [Geometry/01Interfaces/ProfilePlaneInterface.mt](<model_library/Standard Library/Geometry/01Interfaces/ProfilePlaneInterface.mt>) | interface | interface |
| [Geometry/01Interfaces/ProfileSetInterface.mt](<model_library/Standard Library/Geometry/01Interfaces/ProfileSetInterface.mt>) | interface | interface |
| [Geometry/01Interfaces/SolidInterface.mt](<model_library/Standard Library/Geometry/01Interfaces/SolidInterface.mt>) | interface | interface |
| [Geometry/01Interfaces/SolidPairInterface.mt](<model_library/Standard Library/Geometry/01Interfaces/SolidPairInterface.mt>) | interface | interface |
| [Geometry/01Interfaces/SolidSetInterface.mt](<model_library/Standard Library/Geometry/01Interfaces/SolidSetInterface.mt>) | interface | interface |
| [Geometry/01Interfaces/SplineInputInterface.mt](<model_library/Standard Library/Geometry/01Interfaces/SplineInputInterface.mt>) | interface | interface |
| [Geometry/01Interfaces/SurfaceInterface.mt](<model_library/Standard Library/Geometry/01Interfaces/SurfaceInterface.mt>) | interface | interface |
| [Geometry/02Points/LineEndpoint.mt](<model_library/Standard Library/Geometry/02Points/LineEndpoint.mt>) | primitive | supported |
| [Geometry/02Points/PointOffset.mt](<model_library/Standard Library/Geometry/02Points/PointOffset.mt>) | primitive | supported |
| [Geometry/02Points/PointXYZ.mt](<model_library/Standard Library/Geometry/02Points/PointXYZ.mt>) | primitive | supported |
| [Geometry/03Planes/PlaneThroughPoint.mt](<model_library/Standard Library/Geometry/03Planes/PlaneThroughPoint.mt>) | primitive | definition only |
| [Geometry/03Planes/PlaneThroughPointNormal.mt](<model_library/Standard Library/Geometry/03Planes/PlaneThroughPointNormal.mt>) | primitive | supported |
| [Geometry/03Planes/StandardPlane.mt](<model_library/Standard Library/Geometry/03Planes/StandardPlane.mt>) | primitive | definition only |
| [Geometry/04Curves/AngleNormalLine.mt](<model_library/Standard Library/Geometry/04Curves/AngleNormalLine.mt>) | primitive | supported |
| [Geometry/04Curves/FollowAngleLine.mt](<model_library/Standard Library/Geometry/04Curves/FollowAngleLine.mt>) | primitive | definition only |
| [Geometry/04Curves/GuideCurve.mt](<model_library/Standard Library/Geometry/04Curves/GuideCurve.mt>) | primitive | definition only |
| [Geometry/04Curves/SplineCurve.mt](<model_library/Standard Library/Geometry/04Curves/SplineCurve.mt>) | primitive | partial |
| [Geometry/04Curves/TwoPointLine.mt](<model_library/Standard Library/Geometry/04Curves/TwoPointLine.mt>) | primitive | supported |
| [Geometry/05Profiles/CircleProfile.mt](<model_library/Standard Library/Geometry/05Profiles/CircleProfile.mt>) | primitive | partial |
| [Geometry/05Profiles/CircularSection.mt](<model_library/Standard Library/Geometry/05Profiles/CircularSection.mt>) | composition | composition |
| [Geometry/05Profiles/CircularSections.mt](<model_library/Standard Library/Geometry/05Profiles/CircularSections.mt>) | expression/map body | composition |
| [Geometry/05Profiles/ClosedProfile.mt](<model_library/Standard Library/Geometry/05Profiles/ClosedProfile.mt>) | primitive | partial |
| [Geometry/05Profiles/CrossSectionGenerator.mt](<model_library/Standard Library/Geometry/05Profiles/CrossSectionGenerator.mt>) | primitive | definition only |
| [Geometry/05Profiles/RectangleProfile.mt](<model_library/Standard Library/Geometry/05Profiles/RectangleProfile.mt>) | primitive | definition only |
| [Geometry/05Profiles/RectangleProfile2.mt](<model_library/Standard Library/Geometry/05Profiles/RectangleProfile2.mt>) | composition | composition |
| [Geometry/06Solids/ExtrudedProfile.mt](<model_library/Standard Library/Geometry/06Solids/ExtrudedProfile.mt>) | primitive | definition only |
| [Geometry/06Solids/GuidedLoft.mt](<model_library/Standard Library/Geometry/06Solids/GuidedLoft.mt>) | primitive | definition only |
| [Geometry/07Operations/LoftSurface.mt](<model_library/Standard Library/Geometry/07Operations/LoftSurface.mt>) | primitive | backend required |
| [Geometry/07Operations/MultiSectionSurface.mt](<model_library/Standard Library/Geometry/07Operations/MultiSectionSurface.mt>) | primitive | definition only |
| [Geometry/07Operations/Parameterization.mt](<model_library/Standard Library/Geometry/07Operations/Parameterization.mt>) | primitive | definition only |
| [Geometry/07Operations/ProfileProjector.mt](<model_library/Standard Library/Geometry/07Operations/ProfileProjector.mt>) | primitive | definition only |
| [Geometry/07Operations/VolumeSplitter.mt](<model_library/Standard Library/Geometry/07Operations/VolumeSplitter.mt>) | primitive | definition only |
| [Geometry/08Boolean/BooleanDifference.mt](<model_library/Standard Library/Geometry/08Boolean/BooleanDifference.mt>) | primitive | definition only |
| [Geometry/08Boolean/BooleanIntersection.mt](<model_library/Standard Library/Geometry/08Boolean/BooleanIntersection.mt>) | primitive | definition only |
| [Geometry/08Boolean/BooleanUnion.mt](<model_library/Standard Library/Geometry/08Boolean/BooleanUnion.mt>) | primitive | definition only |
| [Geometry/09Assembly/GeometryAssembly.mt](<model_library/Standard Library/Geometry/09Assembly/GeometryAssembly.mt>) | primitive | definition only |
| [Geometry/09Assembly/GeometryGroup.mt](<model_library/Standard Library/Geometry/09Assembly/GeometryGroup.mt>) | primitive | supported |

## Verification

- `library_language_audit.py`: 49 files, zero language errors. Catalogue compilation
  also reports zero problems. Counts: 15 interfaces, seven MT bodies/compositions,
  seven supported primitives, three partial primitives, one backend-dependent
  loft, and 16 definition-only primitives.
- Focused suite: **77 cases, 73 passed, four intentional B2–B5 skips**. It includes
  all-file contracts, the exact three-method/three-wire CircularSection recipe,
  actual Node-value source projection, saving/reloading the changed definition,
  B1 consuming that saved edit, native sections/area/mesh checks, named/typed
  ports and existing model compatibility.
- Additional parser/composite/source/index/library run: **92 cases, three failures
  and 17 errors**. Every remaining failure/error case name is present in the
  recorded earlier baseline. These include missing old fixtures, stale library
  counts and the previous local-frame constraint failure. This is not an
  all-green repository suite. Newly introduced override/reference regressions
  were corrected; composition tests now select their intended rectangle fixture
  explicitly and compare added geometry against the existing geometry.
- Frontend port/projection/selection tests: **26 passed**. Production Vite build
  passed, retaining the existing upstream `use client` and bundle-size warnings.
- Browser verification: actual CircularSection method cards and wires; a live
  circle-node edit producing `radius = 2 m` in MT; expression/map definition
  graphs; and a graph-to-source jump selecting the radius-law declaration.
  The map graph also fits all four nodes after resizing to a 390px mobile viewport.
  The temporary node-edit draft was discarded; no browser test changed a saved
  standard-library definition.

Local ignored evidence is under `output/`: `library-language-audit.json`,
`common-language-final.log`, `common-language-regressions-final.log`,
`common-language-ui.log`, `common-language-build-final.log`,
`common-language-circular-section.png`, `common-language-node-source.png`,
and `common-language-linear-stations.png`. The earlier B1 report is retained
as history; its compute-wrapper examples are superseded.

## Implementation evidence

- `mt_descriptor.py::Parser.body_statement/parse`: common body AST for direct
  modules, expressions and maps; primitive arguments are parsed as expressions.
- `kg2_methods.py::parse_mt/_method_signature`: explicit exports, inferred ordinary
  compositions, checked primitive routing and capability metadata.
- `mt_composites.py::expand_composites`: actual method expansion, public output
  addressing and compatible explicit overrides of implicit method-output objects.
- `mt_descriptor_compile.py::compile_descriptor/Compiler.object_reference/recipe`:
  formal/default bindings, named geometry ports and signature-driven outputs.
- `mt_compute.py::ComputeRuntime.call`: consumes compiled body statements when
  evaluating mapped calls; no CircularSection/LinearStations Python factory.
- `mt_model_source.py::model_source`: source-backed edits write explicit named
  output addresses and dimensional literals.
- `mt_body_graph.py::body_graph`: definition projection of the executable body AST.
  `MTBodyGraph.jsx` exposes its dependencies and source navigation without owning
  authoring state. Ordinary geometry editing continues through NodeModeller's
  existing recipe and source-persistence path.
- `geometry_primitives.py::resolved_circle`: shared geometric validity check for
  editable and mapped evaluation paths.
- `tests/test_library_language.py`, `tests/test_mt_compute.py`, and
  `tests/test_b1_geometry.py`: structural, mutation, persistence and native-geometry
  evidence; the focused run also includes named-port, contract and compatibility
  tests.

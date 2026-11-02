# High-level MT modelling against the Grasshopper blueprint

Later Truss pilot: see [TRUSS_COMPONENT_EXPRESSIONS_PILOT.md](TRUSS_COMPONENT_EXPRESSIONS_PILOT.md).
`B2SimpleTruss/library/Truss.mt` now declares components together and authors
their wiring in `expressions`, with Nodes/Script presentations. The earlier
cross-section syntax described below remains in other MTs; it is not the
current Truss source layout.

2026-10-28, local `codex/grasshopper-benchmarks`. Read [the operation-by-operation blueprint](GRASSHOPPER_MODELLING_BLUEPRINT.md) first. This delivery changes the actual B2 and Wall compositions and their default graph, while preserving their independent projects and original DescriptorReview comparisons. B3–B5 remain pending; ThreeSectionWingLoft remains deferred. Nothing was committed or pushed.

## Standard Library ownership

All **twelve new reusable MTs** are in Standard Library:

| Directory | New files |
|---|---|
| Collections/Lists | PatternMask, DispatchPattern<T>, ZipStrict<A,B>, ConsecutivePairs<T>, Interleave3<T> |
| Collections/Math | MultiplyInteger |
| Geometry/02Points | MovePoints |
| Geometry/04Curves | LineAlongX, ConnectPointPairs, PolylineSegments |
| Geometry/06Solids | SpheresAtPoints |
| Geometry/09Assembly | PrismaticSkeleton |

Pure selection, matching and interleaving stay in Collections. Actual point/line/solid construction stays in Geometry. PrismaticSkeleton is a reusable ring/upright operation, tested with triangular and rectangular bases. No wall-only geometry factory was added to Python. Existing PointOffset, Sphere, Polyline, DivideLine, CountItems, Dispatch and Interleave are reused.

## B2 composition

`User Library/B2SimpleTruss/B2SimpleTruss.mt` constructs an explicit LineAlongX baseline, then calls its project Truss. `library/Truss.mt` contains this executable composition:

```text
baseline + runCount×2 → DivideLine → DispatchPattern [true,false]
                                      matched → bottom Polyline
                                      unmatched → MovePoints(height) → top Polyline
                                      matched + moved → Interleave → web Polyline
                                                                 → SpheresAtPoints(radius)
```

There are no project-level point-building loops, empty accumulation lists or endpoint append statements. The existing Interleave rule naturally retains the extra bottom endpoint. The repeated low-level PointOffset/Sphere declarations remain explicit MT inside their Standard Library definitions.

Public outputs remain `beams: List<Curve>` in bottom/top/web order, `joints: List<Solid>` and `jointCenters: List<Point>`. The reusable Truss now accepts a **Line baseline**, runCount, height and jointRadius. Its configured default baseline provides the standalone 8 m preview; callers override it. Callers that previously supplied length/origin arguments directly to Truss must now supply a Line. The benchmark root retains its original four user-facing controls and constructs that line explicitly.

The root now also has a baseline producer/output, so it can show a construction line as well as the three beam curves. This is an explicit additional producer, not a fabricated beam or a change to beam topology.

## Wall composition

`StraightWallSolid/library/Wall.mt` now has four actual operations: Footprint, ExtrudeClosedProfile, PrismaticSkeleton and independent LineAlongX axis. Its public Solid/Line/Line-list/ClosedProfile contracts are unchanged. PrismaticSkeleton preserves bottom/top/vertical order at each corner. Nominal native volume remains 2.7 m³, and the twelve skeleton endpoint pairs match the captured previous source.

## Language and execution

Declarative MTs explicitly opt in through `descriptor { execution Dataflow; }`. `mt_dataflow.py` computes a stable dependency plan across collections and geometry. It is shared by type checking, execution and graph projection. It rejects cycles, duplicate producers, unknown typed references and top-level imperative control. Methods needing ordered loops/append/if retain Ordered execution and can be called from a declarative composition.

The change is generic language scheduling. B2's selection phase, displacement, weaving, beam order and radius routing are all MT expressions/bindings. No Python branches select a benchmark or build its topology. Missing geometry backends retain diagnostics rather than fabricated solids.

## Node modeller

Output-boundary correction: the former UI-only label "Collected results" is now **Declared class outputs**. It represents the actual output declarations in `methodSignature`, not an instantiated MT. Each pin displays its source reference and has an exact declaration/source-line link in the inspector. Internal loop/branch accumulation boundaries are separately labelled **Updated lists** and explicitly describe existing local list updates. No additional modelling declaration or MT file is invented for either display boundary.

Modelling view is the default for MT body graphs. Actual MT calls, named typed formulas and declared boundaries have compact cards. Literals remain inline; direct-reference bindings are conveyed by wires, with the full expression in the inspector. A single type-preserving binding formula can be inline; an indexing conversion such as List<Point> → Point retains its explicit typed formula block.

Clicking an operation opens one inspector with binding/formula editors, source/definition links and trace details. Implementation view retains the expanded language cards. New source declarations are still inserted through the validated MT-statement editor. The canvas remains a source projection.

Dataflow connections may reference a later source declaration, provided they are typed and acyclic. Ordered bodies retain the backward-dependency restrictions. The method-selection/frame sidebar is reduced to its tab strip in body-graph Node mode, recovering canvas space; Structure, Product and Chat remain accessible.

## Honest comparison

The pre-refactor sources, geometry and graph counts are captured in `tests/benchmarks/high_level_before.json`. Current hashes/counts and reached Standard Library definitions are in `tests/benchmarks/high_level_comparison.json`.

| Metric | Before | After |
|---|---:|---:|
| Truss method graph, including boundaries/formulas | 23 nodes | 12 nodes: 8 MT calls, 2 formulas, 2 boundaries |
| Wall method graph | 17 nodes | 6 nodes: 4 MT calls, 2 boundaries |
| B2 project-owned authored calls, root plus helper | 10 | 10 |
| Wall project-owned authored calls, all three files | 16 | 11 |

B2's root has an additional explicit baseline call. The reduction is therefore in procedural project source and method-view clutter, not a claim of fewer total B2 authored calls. Twelve new shared definitions and their internal loops are counted separately. B2 reaches 21 shared definitions and has 72 trace entries; Wall reaches 14 and has 42. No runtime speedup or exact GH node-count/numerical equivalence is claimed.

## Checks and limits

`tests/test_high_level_modelling.py` verifies the captured B2 beam points/lengths and joint dimensions, unchanged Wall solid and ordered skeleton, arbitrary valid oblique straight baselines, Standard Library ownership, explicit patterns, empty/singleton cases, strict pairs, neighbor closure, native wrappers, cross-section forward references, cycle/type rejection, and source-edit/save/reopen behavior. Existing geometry/source/API tests remain part of regression. Legacy loop compatibility uses the captured old MT source rather than asserting that project-level loops must remain in the refactored models.

The delivery includes updated selected-suite, UI-helper, build and library-audit logs under `output/high-level-*`. Final totals and browser observations are recorded after verification.

Final selected regression: **189 tests, 186 passed, three B3–B5 cases skipped**. UI helpers: **53 passed**. Production build passes with the existing bundle-size warning. Collections/Geometry audit: **117 definitions, zero errors**. Logs: `output/high-level-regression.log`, `output/high-level-ui-tests.log`, `output/high-level-build.log`, `output/high-level-library-audit.json`. This is a selected-suite claim, not a full-repository test claim.

Browser verification: compact connected Truss and four-operation Wall views; operation inspector and real Standard Library definition drill-in; inspectable PointOffset loop inside MovePoints; formula edit from runCount×2 to ×3, producing 25 native joints, then Undo restoring 17; desktop and narrow-screen graph framing. Demonstration source edits were undone without saving. Screenshots: `output/high-level-truss-model.png`, `output/high-level-wall-model.png`, `output/high-level-move-points-body.png`, `output/high-level-wall-mobile.png`.

Remaining limitations: arbitrary curved baselines, solid beam tubes, general nested grid/tree ports, feedback iteration, variable-radius list matching, a full drag-and-drop palette, and caller-context-preserving definition drill-in. Opening a shared definition with required inputs is a definition inspection; it does not fabricate its caller's current data. Narrow-screen overview requires zoom/pan for node text. Dependency-incremental reevaluation remains pending.

Immediate next step: review the Truss/Wall modelling views and source; then implement explicit structured results and transpose for B3 using these shared operations.

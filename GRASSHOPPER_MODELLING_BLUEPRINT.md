# Grasshopper blueprint for compact executable MT modelling

2026-10-28. Scope: improve B2's actual composition and the shared expression/collection layer; reuse the same contracts for StraightWallSolid. B3–B5 remain pending and ThreeSectionWingLoft stays deferred. All new reusable operations belong in Standard Library. Benchmark roots remain in their independent User Library projects.

## Reference and current gap

McNeel [tutorial 2.5.3, Simple truss](https://developer.rhino3d.com/guides/grasshopper/gh-algorithms-and-data-structures/data-structures/#25-tutorials-data-structures) is the functional blueprint. The user supplied its completed graph. The tutorial divides a baseline into twice the run count, selects alternating points, lifts the upper set, weaves ordered points, constructs three polylines and spheres. We preserve MT's existing bottom-first ordering and nominal R=8 fixture; tutorial display defaults differ. The reference .gh has not been run in Rhino; this is not a numerical equivalence claim.

| Blueprint operation | Before this change | Required implementation / placement |
|---|---|---|
| Input baseline | Three construction modules inside project Truss | Geometry.Curves.LineAlongX in Standard Library; explicit Line input on Truss |
| Twice the run count | Scalar let plus verbose source card | Typed compact named formula; optional actual Collections.Math.MultiplyInteger |
| Divide | Existing MT-authored DivideLine | Reuse unchanged |
| Alternating selection | Per-item indexing inside project loop | Collections.Lists.PatternMask + DispatchPattern<T>, composing CountItems and Dispatch |
| Move upper points | Project loop with PointOffset | Geometry.Points.MovePoints, using actual PointOffset declarations internally |
| Weave | Ordered appends plus explicit final endpoints | Reuse Collections.Lists.Interleave<T>, retaining unequal tail |
| Three beam paths | Existing native Polyline | Reuse three actual Polyline calls |
| Joints | Project Sphere loop | Geometry.Solids.SpheresAtPoints, actual Sphere calls internally |
| Public results | Explicit beams/joints/centers | Preserve all three named typed outputs |

The goal is approximately the same modelling granularity as the reference **inside Truss**, not merely a collapsed outer Truss node. Source actions, execution traces, captures and append bookkeeping belong in the expanded implementation view/inspector. Inline formulas and typed ports remain directly inspectable/editable.

## Shared collection contracts

- PatternMask repeats an explicitly supplied Boolean pattern to the requested count; empty pattern with nonzero count is rejected.
- DispatchPattern exports complementary lists and their original indices, using strict Dispatch after mask expansion.
- ZipStrict<A,B> validates equal lengths and exposes two aligned typed lists plus count. It does not introduce an opaque untyped tuple or silently broadcast.
- ConsecutivePairs<T> exposes aligned neighboring lists with explicit open/closed behavior.
- Interleave retains its existing alternating unequal-tail rule.
- Interleave3<T> uses equal-length three-stream row order; it is reusable and does not contain wall-specific connectivity.
- Shared scalar parameters such as one joint radius are explicitly declared by the list-level geometry MT, not inferred by automatic repeat-last matching.

Geometry construction stays under Geometry and in geometry sections. Pure selection/pairing/weaving stays under Collections and in collections sections. The runtime's current source-order execution cannot otherwise resolve geometry → collection → geometry dependencies without misplaced declarations.

## Execution and graph contract

New declarative compositions explicitly opt into `descriptor { execution Dataflow; }`. Their top-level statements are module declarations, immutable lets and checks. A shared dependency plan orders them across section boundaries, rejects cycles and duplicate producers, and is used by static validation, execution and graph projection. Ordered loops/append/if bodies keep their current semantics and remain inspectable in called MT definitions. Root control blocks are not silently reordered in Dataflow mode.

Default modelling cards are compact actual MT instances and typed formulas. The implementation view retains source spans and diagnostics. Signature boundaries remain labelled as boundaries, not fabricated MT instances. A reconnection may point to a later source declaration in Dataflow mode only when the resulting dependency graph is acyclic and type-correct. Source patch/recompile/save remains authoritative.

## Wall reuse

Standard Library additions Geometry.Curves.PolylineSegments and ConnectPointPairs compose ConsecutivePairs/ZipStrict with actual TwoPointLine calls. Geometry.Assembly.PrismaticSkeleton composes MovePoints, two closed perimeter line sets, vertical pairs and Interleave3. Wall keeps Footprint, native extrusion, independent axis and explicit outputs; its existing twelve-line order is preserved. No project-specific Python geometry factory is introduced.

## All eight benchmark positions

| Benchmark | Existing MT capability | Remaining blueprint requirement |
|---|---|---|
| B1 variable pipe | MT stations, typed Map, circular profiles, ordering and native open ruled circular loft | Keep its geometry regression; no claim of arbitrary profile/curve lofting or Rhino equivalence |
| B2 simple truss | Native polylines/spheres; now pattern selection, list movement and weaving as explicit Standard Library MT calls | Validate supplied straight lines, high-level graph and provenance; arbitrary curved baseline remains outside the slice |
| B3 sloped roof | Reusable Truss with explicit baseline and named multi-outputs | Structured per-truss results, rectangular row/column contracts, transpose and neighbor links; current public ports reject nested collections |
| B4 diagonal panels | Strict pairing, neighboring lists, native closed polygon profiles | Grid addresses/boundaries and a genuine native triangular face operation; an outline or extrusion is not the required face |
| B5 weaving | Pattern selection, point-list movement, interleave and straight polylines | Genuine multipoint interpolating curves, structured transpose, native surface evaluation and correctly matched local normals |
| MT1 RibFrameRectangles | Independent RibFrameCollections implementation | Preserve its original comparison fixture; future shared-helper migration must retain geometry and identity |
| MT2 StraightWall | Independent native StraightWallSolid | Shared PrismaticSkeleton replaces procedural project loops; retain solid, axis and ordered skeleton |
| MT3 ThreeSectionWing | Original comparison preserved; new project registered | Deferred by user instruction; no wing loft is claimed |

Only B2/Wall composition and shared foundations are changed in this tranche. The five tutorial references remain in GRASSHOPPER_BENCHMARK_ROADMAP.md and B2_B5_TEST_GOALS.md.

## Verification gates

1. New library contracts: empty/singleton/unequal inputs, pattern phase, strict matching, units and output types.
2. Cross-section execution: forward dependencies, cycles, unknown producers, typed formulas; ordered loops unchanged.
3. B2: nominal 17 joints / three polylines / 31 segments; count and dimension changes; genuine native solids; arbitrary valid supplied straight baseline.
4. Wall: same solid volume/bounds, independent axis and twelve ordered skeleton lines.
5. MT-only law/primitive edits change actual geometry; save/reopen and stale-hash handling; Node edits generate source.
6. Compare visible modelling nodes, expanded authored calls and newly shared definitions separately. Fewer cards alone do not prove runtime improvement.
7. Browser: compact connected modelling view, formula editing, implementation expansion, Configure/Undo, native preview, desktop/mobile framing.

This file is the blueprint. The delivery report records the implementation actually achieved, exact checks and remaining limitations.

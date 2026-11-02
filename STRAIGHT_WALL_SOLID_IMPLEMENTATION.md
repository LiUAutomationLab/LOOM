# StraightWallSolid: independent MT-driven solid benchmark

Follow-up: [B2 Simple truss](B2_SIMPLE_TRUSS_IMPLEMENTATION.md) is now implemented. The wing is deferred and B3 is the next priority; test counts below describe the wall milestone.

2026-10-27, local branch `codex/grasshopper-benchmarks`. The second revisited model is now implemented in its own project. The original DescriptorReview wall remains unchanged. No commit or push was performed. The suite still has eight benchmarks; ThreeSectionWingLoft and B2–B5 remain pending.

## Model and execution boundary

| File | Responsibility |
|---|---|
| `model_library/User Library/StraightWallSolid/StraightWallSolid.mt` | Six configuration values/domains; one Wall instance |
| `model_library/User Library/StraightWallSolid/library/Footprint.mt` | All four XY corner coordinate formulas, vertex order, +Z plane, closed profile instance |
| `model_library/User Library/StraightWallSolid/library/Wall.mt` | Explicit extrusion instance/bindings; MT loop for top-corner offsets; MT loop for bottom/top/vertical connections; independent axis |
| `model_library/Standard Library/Geometry/05Profiles/ClosedPolygonProfile.mt` | Generic typed `List<Point> → ClosedProfile` primitive contract |
| `model_library/Standard Library/Geometry/06Solids/ExtrudeClosedProfile.mt` | Generic typed ClosedProfile, Plane and distance → Solid primitive contract |
| `geometry_extrusion.py` | Open CASCADE polygon/face validation, capped normal prism, validity/closure/mass checks and tessellation |

The model exports only **solid: Solid, axis: Line, skeleton: List<Line>, footprint: ClosedProfile**. Child outputs are not implicitly exported.

The executable modelling decision is visible in Wall.mt:

```mt
module StraightWallSolid.library.Footprint footprint {
  length = inputs.length; thickness = inputs.thickness;
  profileCenterX = inputs.profileCenterX;
  profileCenterY = inputs.profileCenterY;
};
module Geometry.Solids.ExtrudeClosedProfile body {
  profile = geometry.footprint.profile;
  plane = geometry.footprint.plane;
  distance = inputs.height;
};
```

Footprint uses `centre − dimension / 2` and `centre + dimension / 2` formulas in MT. Wall authors which corners connect, how top corners move, the axis endpoints, and which lists/objects are public. The backend receives the evaluated ordered points, plane and distance. It does not receive a wall name, length/thickness parameters or a box-making instruction. It calls `BRepBuilderAPI_MakePolygon`, `BRepBuilderAPI_MakeFace` and `BRepPrimAPI_MakePrism`. Tests also execute triangles, concave polygons, tilted planes and negative distances.

The Python interpreter remains necessary for MT semantics and generic kernel primitives. The 3D projection in `mt_value_evaluator.py` forwards native tessellation and the actual MT-generated skeleton. It does not reconstruct the wall from dimensions. An MT-only saved footprint edit turns the wall into a trapezoid and changes native volume; an MT-only extrusion binding edit doubles native height without changing the independently authored skeleton.

## Dataflow and source authoring

```text
saved MT files → parsed signatures/body → validated calls → interpreter → native profile/solid
                                     ↘ graph/KG projections             ↘ measurements + mesh

Configure / 3D parameter / instance-binding edit → MT draft → recompile + evaluate → preview
                                                      ↘ Undo/Redo history
Save with source-hash check → .mt file → reopen/re-evaluate
```

Model state is persisted as MT source. Temporary recipes, generated instances, kernel caches, meshes and SQLite records remain derived.

The compiler now routes an explicitly declared geometry **value input** from a public computed output without treating it as a numeric property. This is separate from existing legacy geometry-object inputs. A two-root-node test connects Footprint.profile and Footprint.plane directly to ExtrudeClosedProfile, evaluates a 6 m³ result, changes distance through recipe-to-source projection and verifies an 8 m³ result. A Plane-to-ClosedProfile mismatch is rejected. The UI connector helper offers exactly compatible runtime geometry values without creating legacy objects.

The Node modeller now displays actual runtime status for computed geometry ports even when no legacy recipe object exists. Result inspection keeps runtime identities separate from authoring object IDs. The 3D view supports native solids, measured volume, selectable public polygon boundaries and producing-MT provenance. Loft-specific metadata is conditional, so a solid does not require a fictitious loft-input list.

## Benchmark comparison

| Metric | Preserved StraightWall | New StraightWallSolid |
|---|---:|---:|
| Project-owned authored method calls, including helpers | 20 | 16 across three MTs |
| Root authored method calls | 20 | 1 |
| Visible root boxes, All geometry, internals collapsed | 30 | 7 |
| Shared Standard Library definitions reached | 4 | 6, including the two new generic primitives |
| Generated points / lines | 14 / 13 | 10 / 13 |
| Native solid | None | One valid closed solid |
| Nominal volume | Descriptive only | 2.7 m³ measured by native mass properties |
| Native faces / preview triangles | None | 6 / 12 |

All 13 straight lines match the original by an undirected endpoint-coordinate multiset comparison. Both have eight unique coordinates; the new model retains independent axis endpoints but does not recreate four redundant original point identities. There is also one explicitly exported closed footprint boundary curve.

This is a **20% reduction in project-owned authored calls** while adding a real solid. Collapsing the Wall component accounts for part of the visible-node reduction; it is measured separately. The original has 28 expanded recipe methods; the new model has one interpreter entry and 28 interpreter call-trace entries. Those representations are not equivalent work counters. No runtime speedup is claimed. The input-keyed geometry caches avoid rebuilding identical native profiles/solids; full dependency-incremental evaluation and compact traces remain future work.

Exact source hashes, definitions and measurements are in `tests/benchmarks/straight_wall_comparison.json`. The original source hashes for all three revisited models are checked against `revisit_baselines.json`.

## Acceptance and limitations

| MT2 criterion | Result |
|---|---|
| Executable closed footprint | Pass: native simple planar polygon validation |
| Executable extrusion | Pass: native capped normal prism |
| Valid closed solid | Pass: TopAbs_SOLID, native validity analyzer and closed shell |
| Nominal 2.7 m³ volume | Pass: native mass properties and independent signed triangle-volume integration |
| Axis and skeleton independent outputs | Pass: one axis and twelve edges; axis-length changes do not change solid/skeleton |
| Dimensions and position | Pass: changed native volume/bounds; invalid dimensions/units rejected |
| Modelling intent in MT | Pass: MT-only corner and extrusion-binding edits change the native result |
| Source round-trip / graph bindings | Pass: draft/saved distinction, instance-binding edit, direct root connections, save/reopen and exact preview payload |
| 3D and provenance | Pass: desktop/mobile preview, explicit output selection, source path/line and call chain |
| Missing backend | Pass: failure diagnostics and no fabricated solid/mesh |

The new primitive supports simple straight-edge planar polygons with 3–128 vertices and a nonzero normal extrusion. Holes, arc/spline boundaries, booleans, openings, full IFC semantics, arbitrary-direction sweeps, multi-solid list preview and Rhino/GH numerical equivalence are not implemented by this slice. ClosedProfile uses an interpreter geometry schema; this does not introduce arbitrary MT-authored record schemas. Volume is a native result measurement, not a newly introduced MT Volume scalar type.

The older `ClosedProfile.mt` (Curve collection → Profile) and `ExtrudedProfile.mt` (legacy Profile/Plane → Solid) retain their previous partial/definition-only support. They have different contracts and were not silently reclassified as executable. Use the explicitly named new primitives for this supported polygon path.

## Verification and what to check

Selected regression suite: **152 tests, 148 passed and four B2–B5 cases skipped**. UI helper suite: **44 passed**. Production build passed with the existing bundle-size warning. Collections/Geometry language audit: **82 definitions, zero errors**. This is a selected-suite claim, not a full-repository test claim.

Evidence: `tests/test_straight_wall_solid.py`, retained frame/B1/ConceptAircraft/source/recipe tests, `ui/test-component-ports.mjs` and `ui/test-geometry-selection.mjs`. Logs: `output/straight-wall-regression.log`, `output/straight-wall-ui-tests.log`, `output/straight-wall-build.log`, `output/straight-wall-library-audit.json`.

Browser checks verified the seven-node root and four evaluated outputs, native solid/volume, shared 3D height edit reflected in Configure and MT source, Undo/Redo, and selecting the solid to open its producing Wall MT. Height 2 → 3 changes volume 2.7 → 4.05 m³. Demonstration edits were undone without saving. The 390×844 preview has a framed nonblank 354×451 canvas; the temporary viewport override was reset.

To test manually:

1. Reload `http://127.0.0.1:3033/`, search StraightWallSolid and open its root MT. Expect six parameter nodes and one Wall with four public outputs.
2. Open 3D and scroll the inspector to the native result: **closed solid, six faces, volume 2.7000 m³**.
3. Set height to 3 m in Configure or 3D and press Enter. Expect volume **4.0500 m³** and `default 3 m` in MT source. Undo/Redo, then restore 2 m. Save only intentional changes.
4. Change axisLength independently. Its endpoint changes while solid volume and skeleton remain fixed. Undo.
5. Select solid or footprint in the object selector, then open the producing MT. Inspect Footprint corner formulas and Wall extrusion/connectivity bindings. Scripted loops remain readable MT implementation statements.

Screenshots: `output/straight-wall-original-nodes.png`, `output/straight-wall-new-nodes.png`, `output/straight-wall-solid-3d.png`, `output/straight-wall-mobile.png`.

## Immediate next step

Build **ThreeSectionWingLoft** in its already registered independent project. First implement and test a reusable executable section-curve contract and native loft of those actual curves; author section transforms, skin grouping and explicit mirroring in MT. Preserve and compare the original wing skeleton. Verify sampled section geometry, skin validity/bounds and mirrored geometry independently before claiming the wing benchmark passes. B1 remains an open ruled circular-section shell, and B2–B5 remain pending.

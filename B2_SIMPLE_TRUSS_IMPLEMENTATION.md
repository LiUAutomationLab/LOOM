# B2: MT-authored simple truss and native geometry

Current composition and canvas: [high-level modelling delivery](MT_HIGH_LEVEL_MODELLING_IMPLEMENTATION.md), 2026-10-28. Truss now accepts a baseline and composes Standard Library list-level methods; its project loops have moved into reusable definitions. The remainder of this report is the earlier implementation snapshot, including its earlier counts and source layout.

2026-10-27, local `codex/grasshopper-benchmarks`. B2 is implemented in the independent **B2SimpleTruss** project. ThreeSectionWingLoft remains deferred; B3–B5 remain pending. No commit or push was performed.

The official reference is [McNeel tutorial 2.5.3](https://developer.rhino3d.com/guides/grasshopper/gh-algorithms-and-data-structures/data-structures/#25-tutorials-data-structures), with its [Grasshopper definition](https://developer.rhino3d.com/guides/grasshopper/gh-algorithms-and-data-structures/data-structures/Tutorial-2-5-3-Simple-truss.gh). Local invariants are verified; the GH binary has not been run in Rhino or numerically compared with MT.

## What is authored in MT

| File | Responsibility |
|---|---|
| `model_library/User Library/B2SimpleTruss/B2SimpleTruss.mt` | Four configuration parameters and one reusable Truss instance |
| `model_library/User Library/B2SimpleTruss/library/Truss.mt` | Baseline endpoints, subdivision count, even/odd station selection, vertical offsets, weaving, beam order, repeated joint construction and explicit exports |
| `model_library/Standard Library/Geometry/04Curves/DivideLine.mt` | MT-authored straight-line interpolation, equal parameters and endpoint inclusion; uses an actual Collections.Range instance |
| `model_library/Standard Library/Geometry/04Curves/Polyline.mt` | Generic ordered-point-list → native Curve contract |
| `model_library/Standard Library/Geometry/06Solids/Sphere.mt` | Generic center/radius → native closed Solid contract |

`geometry_curves_solids.py` supplies generic Open CASCADE polygon-wire and sphere calls. `geometry_mesh.py` validates/measures/tessellates native solids. Neither contains the truss division, alternating selection or beam-connectivity algorithm. The 3D translator forwards the evaluated points, native polyline segments and native sphere triangulation.

The central MT pattern is deliberately readable:

```mt
for each run in range(inputs.runCount) {
  let Point bottom = geometry.divided.points[run * 2];
  module Geometry.Points.PointOffset top {
    referencePoint = geometry.divided.points[run * 2 + 1];
    dx = 0 m; dy = 0 m; dz = inputs.height;
  };
  append bottom to bottomPoints;
  append top.point to topPoints;
  append bottom to webPoints;
  append top.point to webPoints;
}
```

MT then appends the final bottom station, creates bottom/top/web polylines and iterates the ordered web points to instantiate Sphere. There is no hidden Python truss factory. Copied-library tests modify only the saved MT height/radius expressions and beam bindings; the native positions, volumes and beam lengths change accordingly.

## Explicit inputs and outputs

The root exposes configuration controls for runCount, length, height and jointRadius. The reusable Truss also declares originX/Y/Z defaults for later placement/repetition in B3.

Only three public outputs are declared:

- **beams: List<Curve>** — ordered bottomBeam, topBeam, webBeam;
- **joints: List<Solid>** — native spheres in station order;
- **jointCenters: List<Point>** — matching ordered points for inspection and later structured connections.

Internal baseline, divided points and temporary bottom/top lists are not automatically exported. Beam and joint lists connect directly to typed consumers; tests connect them to CountItems<Curve> and CountItems<Solid> and reject mismatches.

`runCount` replaces the ambiguous former B2 fixture name `spanCount`. R runs mean **2R subdivision intervals and 2R+1 joint locations**. Supported run count is 2–64. The lower limit keeps the top beam an actual polyline with at least two points.

## Nominal geometry and acceptance

Defaults: R=8, length=8 m, height=2 m, joint radius=0.08 m.

| Check | Verified result |
|---|---|
| Division | 16 equal intervals; both endpoints included |
| Alternation | Station i has x=i×0.5 m; odd stations at z=2 m and even stations at z=0 |
| Beam paths | Three actual native polylines, with 9/8/17 ordered points |
| Beam segments | 8 bottom + 7 top + 16 web = **31**, with no duplicate or zero-length segments |
| Native lengths | Bottom 8 m; top 7 m; web 32.984845004941285 m |
| Joints | **17 valid native closed sphere solids**, not point-marker substitutes |
| Joint 6, zero-based | Center (3,0,0) m; radius 0.08 m; native volume 0.0021446605848506324 m³ |
| Changing counts | R=2,3,11,64; expected endpoints, counts, alternation and stable public index IDs |
| Parameters | Length, height, radius and reusable origins affect actual native geometry; invalid units/counts/radii rejected |
| Public contracts | Exactly List<Curve>, List<Solid>, List<Point>; direct typed consumers tested |
| Provenance | Public list index, source point, actual Sphere declaration path/line, MT call chain and source map |
| Source persistence | Draft/saved distinction, save/reopen, stale-hash rejection, instance-binding changes and exact source-only HTTP preview |
| Graph | Five collapsed root nodes; source-backed instance edits; root layout saved/reopened from MT diagram annotation |
| Visibility | Beams, joints and point centers can be independently hidden without changing MT or native evaluation |
| Failure handling | Missing native backend produces diagnostics and no fabricated solid result |

The native polyline test inspects an actual wire and vertex order. Sphere tests inspect a native analytic spherical surface, solid validity, radius/location, bounds, area and volume. Every preview sphere vertex lies on its native sphere. Count tests verify segment endpoint connectivity independently of preview pixels. DivideLine is also tested on a non-axis-aligned 3D line.

## Preview and dataflow changes

`mt_value_evaluator.py` now projects **List<Curve> and List<Solid>** outputs. Public solid values retain metadata and a preview ID; native vertices/triangles live in the derived mesh array. Traces retain solid contracts, measurements and provenance, plus preview counts, without copying every triangle into each enclosing call's outputs.

`ui/src/previewOutputs.js` groups rendered results by producing instance and explicit output port. Visibility filters already-resolved segments, so hiding a point output does not break another output's line endpoints. Visibility is presentation state and never writes modelling instructions. Native solid picking takes precedence over an occluded point marker; joint spheres can therefore be selected as real solids.

3D previews send MT source and parameter overrides instead of posting the derived meshes/recipe again. Node-to-source layout/parameter projection sends the authored geometry fields, recipe and positions while omitting the derived wireframe and entire library-document copy. This avoids the 2 MB request limit without raising it. Undo/Redo already uses source-only requests. Tests cover compact request sizes and server-side layout/source round-tripping.

All native results remain derived. Saving writes MT source; no mesh, truss canvas document or SQLite record becomes a second modelling source.

## Modelling-work and execution metrics

The root has **five visible nodes: four parameters and one Truss**. There are **10 project-owned authored calls** across the root and helper MT, independent of run count. The new shared DivideLine definition adds two authored calls; Polyline and Sphere add explicit primitive contracts backed by generic native operations. Twelve shared MT definitions are reached by the nominal evaluation. Full paths, source hashes, beam lengths and counts are recorded in `tests/benchmarks/b2_implementation.json`.

Nominal evaluation has one outer recipe entry and 63 interpreter call-trace entries. Those counts describe different representations. No GH node-count reduction or runtime speedup is claimed without a measured reference. Native polyline/sphere caches use actual geometry inputs. Full dependency-incremental reevaluation remains unimplemented, and derived workspace responses remain materially larger than source-only requests.

## Verification and manual checks

Selected suite: **167 tests, 164 passed and three B3–B5 acceptance cases skipped**. B2's formerly skipped nominal acceptance is now executable. UI helper suite: **49 passed**. Production build passes with the existing bundle-size warning. Collections/Geometry audit: **85 definitions, zero errors**. This is a selected-suite claim, not a full-repository test claim.

Evidence: `tests/test_b2_simple_truss.py`, `tests/test_benchmark_baseline.py`, retained wall/frame/B1/ConceptAircraft/source tests and `ui/test-preview-outputs.mjs`. Logs: `output/b2-regression.log`, `output/b2-ui-tests.log`, `output/b2-build.log`, `output/b2-library-audit.json`.

At `http://127.0.0.1:3033/`:

1. Search **B2SimpleTruss** and open its root MT. Expect five root nodes and the three explicit list outputs.
2. Configure: set runCount from 8 to 11 and press Enter. Expect 23 native spheres and three polylines. MT source must contain `default 11`. Undo/Redo, then restore 8.
3. In 3D, turn **jointCenters** off. Toggle **beams** and **joints** separately. With beams and point markers hidden, the native sphere meshes must remain; with joints hidden, the three beam curves must remain.
4. Select **joints 6**. Inspect its center (3,0,0), physical radius, native volume and producing-MT line. Open the producing Truss MT and inspect the repeated Sphere declaration.
5. Change height or radius through Configure or the 3D controls. Geometry and MT source must agree; Undo all demonstration edits. Save only intentional changes.
6. Move a root node, inspect the MT diagram annotation, save/reopen an intentional test edit and confirm layout plus unchanged geometry. Automated persistence tests use copied libraries.

Browser verification includes compact ports, independent output visibility, selecting joint 6, parameter/source updates, Undo/Redo and desktop/mobile preview. Demonstration model edits are restored without saving. Screenshot files use the `output/b2-` prefix.

## Limits and immediate next step

This is a straight-baseline truss with open polyline beam paths and physical joint spheres. It does not create solid beam tubes, arbitrary-curve arc-length division, variable per-joint radii, general data trees or a numerical Rhino/GH equivalence proof. The top beam requires at least two runs. Existing mixed legacy geometry-object/value adapters remain limited; this does not claim every legacy geometry producer can feed every new value input.

Next is **B3SlopedRoof**, in a separate project: repeat the actual Truss MT, retain per-truss branch identity, vary height with an MT law, transpose the point structure and connect matching neighboring stations. Structured result handling must be made explicit rather than silently flattening all repeated outputs. B4/B5 follow; ThreeSectionWingLoft remains deferred.

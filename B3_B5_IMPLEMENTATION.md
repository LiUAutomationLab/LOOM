# B3–B5: structured MT geometry and an honest high-level graph

Current update: [direct module declarations and performance fixes](MT_DIRECT_MODULES_AND_PERFORMANCE.md).
The implementation below records the earlier delivery; components wrappers have
now been removed from the canonical Standard Library and B2–B5 compositions.


Local `codex/grasshopper-benchmarks`, 2026-10-29. MT remains the durable model.
ThreeSectionWingLoft is paused. Nothing is committed or published.

## Architecture retained

All new definitions use the existing `methodSignature`, `configuration`,
`components`, and single `algorithm` form. Component nodes are actual MT calls.
Loops, formulas, neighborhood selection, ordering, phases and displacement laws
are implemented in MT. Python adds general nested-list contracts, projection of
evaluated geometry, and four explicit native operations. No Python code dispatches
on a benchmark model/class name. The KG remains a derived, read-only index.

There are 15 new Standard Library MTs and four new User Library files. The original
DescriptorReview models and B2 Truss source are preserved. Each benchmark has its
own new project. Standard Library additions do not reference User Library classes.
B3's project helper explicitly calls the existing B2 Truss.

## Actual projects and default modelling views

| Project | Actual top-level MT calls | Nominal local result |
|---|---:|---|
| [B3SlopedRoof](<model_library/User Library/B3SlopedRoof/B3SlopedRoof.mt>) | 3 | Five actual B2 trusses, 15 beam polylines, 85 native joints, 17 cross-beam polylines |
| [B4DiagonalPanels](<model_library/User Library/B4DiagonalPanels/B4DiagonalPanels.mt>) | 3 | A 4×5 point grid produces 12 native triangular faces |
| [B5WovenCurves](<model_library/User Library/B5WovenCurves/B5WovenCurves.mt>) | 5 | A 7×9 sampled grid produces seven row and nine column native interpolated curves |

These counts exclude the labelled class input/output boundaries. They describe
top-level declarations, not the total implementation complexity or runtime calls.
B3 also owns four call declarations inside TrussArray and reuses B2's ten-call
Truss. Standard Library helpers and generated instances remain inspectable.
Fewer visible nodes do not establish faster evaluation or Rhino/GH equivalence.

### B3

[TrussArray](<model_library/User Library/B3SlopedRoof/library/TrussArray.mt>)
positions each baseline along Y and sets height to `baseHeight + index*heightStep`.
Its actual B2 Truss calls retain branches of beams, joint centers and solids.
Explicit MT Flatten calls gather the geometry for a convenient flat public view.
The root connects joint rows to Transpose, then PolylineRows. Five rows of 17
joints become 17 columns of five corresponding joints, without implicit matching.
The historical fixture name `spanCount` is made explicit as B2's `runCount`:
eight runs means sixteen subdivision intervals and seventeen joint locations.

Preview identities use the declared nested addresses, so a joint remains
`jointSolids[truss][localJoint]` when either count changes. Public aliases are
drawn once; their data retains its declared shape.

### B4

RectangularGrid counts points. RelativePairs selects an explicit `[+1,+1]`
neighbor and excludes invalid boundary addresses. OffsetTriangles constructs
`[A, B, B + offset*Z]`, following the tutorial's diagonal-triangle construction.
The boundary is an actual ClosedPolygonProfile MT call, then PlanarFace builds
a native face. A closed outline alone does not pass. For unit grid steps and
0.25 m offset, each face area is `sqrt(2)*0.25/2` m².

### B5

RectangularPatch declares four corners in MT; its width, depth, X/Y rise and
far-corner twist control a native bilinear Bezier patch. SampleGrid declares the
UV traversal and retains matching point, UV and unit-normal grids. The native
sampler obtains each point and derivatives from that patch. WeaveGrid declares
the signed checkerboard law and its opposite crossing family, then explicitly
transposes the latter. InterpolateRows creates a native B-spline through every
ordered input point. The preview samples that native curve; it does not draw
straight chords through the controls or use the old two-endpoint Hermite path.

Rise parameters give tilted variants; twist gives a nonplanar patch with changing
normals. Displacements follow the sampled local unit normal. Offset zero is valid
for weaving; zero B4 offset is rejected because its triangles collapse.

## Standard Library additions

| Library | New MTs |
|---|---|
| Collections/Lists | Transpose, Flatten |
| Collections/Grids | RelativePairs |
| Geometry/Points | RectangularGrid, OffsetAlongNormal, WeaveGrid |
| Geometry/Curves | InterpolatedCurve, InterpolateRows, PolylineRows |
| Geometry/Surfaces | PlanarFace, BilinearPatch, RectangularPatch, SurfacePointNormal, SampleGrid, OffsetTriangles |

`List<List<T>>` and deeper ordered lists use the existing type syntax, up to four
list levels and the existing bounded-list/step budgets. They are not a general
Grasshopper path tree. Transpose requires rectangular rows and fails on ragged
input. RelativePairs has an explicit bounded-neighbor policy. There is no silent
flattening, repeat-last, scalar broadcast or null padding on connections.

## KG viewer correction and source/preview projections

The index already stored `algorithm.body`, computed values, loops, conditions
and appends. Both KG viewer projections filtered those kinds out. The viewer
now retains them and labels Algorithm, Components and legacy sections accurately.
The indexed body retains its real MT source text; the index version is bumped
to rebuild older rows. Language records remain distinct from Module instances.

Node output badges show evaluated shape and item counts, such as `5 × 17`.
The operation inspector exposes ordered values. Nested geometry is projected
to preview leaves without changing its typed public data; aliases are deduplicated.
Each generated leaf keeps its collection path and producing MT call chain.
The 3D inspector exposes instance provenance and ordered source points, and
correctly labels face collections as native geometry rather than solids.
Node connections and Configure edits still patch MT drafts; Save persists MT.

## Backend boundaries

`geometry_surfaces_curves.py` contains general Open CASCADE face construction,
bilinear patch construction, normalized UV derivative sampling and open
interpolation. The MTs select/configure those operations explicitly in their
algorithm body. Existing SplineCurve, descriptive profiles and unsupported
Boolean/general loft declarations retain their previous capability status.

Current limits: polygon faces use simple planar boundaries; surface sampling
accepts native bilinear patches only; open interpolation accepts 2–256 points;
full data trees, arbitrary imported/NURBS surface sampling, periodic interpolation,
beam tubes and general incremental reevaluation are not implemented here.
Backend caches remain bounded; a changed draft is still fully evaluated.

## Verification and user checks

`tests/test_b3_b5.py` checks independent areas, native interpolation distances,
analytic-versus-native normals, transpose and boundary policies, changing counts,
stable identities, real MT node declarations, draft/save/reopen, stale saves,
node binding edits and indexed algorithm source. Existing B1/B2/frame/wall
regressions are rerun. Final test totals and browser evidence follow below.

In Studio, open each new project and inspect its compact Node view, Configure
controls, Source and 3D. For B3 change truss count, run count, spacing and height
step; inspect `jointRows` versus `jointColumns`. For B4 change either grid count
or offset and select a face. For B5 change row/column counts, phase, rise and
twist; inspect both curve families and their ordered source points. Undo temporary
edits. Open Truss in KG and expand Algorithm; its connections should be inspectable.

References: [McNeel's advanced data-structure tutorials](https://developer.rhino3d.com/guides/grasshopper/gh-algorithms-and-data-structures/advanced-data-structures/#37-tutorials-advanced-data-structures).
The GH binaries have not been executed locally. Native MT measurements establish
the stated local invariants, not numerical equivalence with a Rhino/GH run.


## Final verification, 2026-10-29

- 172 targeted Python regression tests passed, including B1/B2, frame/wall,
  library migration, nested lists, configuration and B3–B5.
- After the final indexed-source/identity changes, all 13 B3–B5 tests passed
  again; the KG visualization source-body test passed again after the final DTO fix.
- 73 selected UI helper tests passed; the production UI build passed. The final
  concise inspector change also passed its 13 collection/selection helper checks.
- The full-suite snapshot ran 421 tests: 374 passed, 47 failed, zero skipped.
  Of those failures, 45 are pre-existing workflow/missing-fixture failures;
  two obsolete assertions (fixed library count and rejection of nested Map lists)
  were updated and passed in the 172-test recheck. The complete suite has not
  been rerun since those updates, so it is not reported as green.
- Language audit: 133 Collections/Geometry MT files, zero errors. Catalogue:
  184 total MT files, 150 Standard and 34 User, zero catalogue problems.

Browser checks exercised all three compact node graphs and native previews.
B3 truss count 5→3 produced 85→51 joints and was undone. B4 face selection
showed the [1,1] address, its three producing point IDs, coordinates and area.
B5 rise/twist produced a visibly curved native support and two interpolated
families. Selecting a row curve then switching to Node selected the actual
InterpolateRows MT instance and its ordered input connection.

The KG now shows Truss Components (10) and Algorithm (1); selecting algorithm.body
and opening MT source displays its real bindings. The visualization endpoint
retains a capped source excerpt for computation bodies; it still strips raw
revision/file source. Longer bodies are explicitly marked as excerpts.

Undo/Redo was additionally tested while a shared MT definition temporarily changed
its derived geometry. Undo restored the root offset from 0.2 to 0.1, reevaluated
with the changed shared law (0.125 point displacement), and preserved Redo.
Redo restored 0.2; a subsequent Undo worked. The shared MT was then restored
byte-for-byte. No browser test changes were saved; all 34 User files match the
post-implementation source checkpoint. Restored history entries now rebase their
derived geometry instead of introducing a new edit and clearing Redo.

Inspector input lists are summarized by shape/count rather than dumped as JSON;
ordered coordinates and producing call chains remain available in disclosures.
Native open faces render translucently so the woven curves remain visible.

A narrow-viewport browser override was attempted, but the browser remained
1280×720. Narrow/mobile usability is **unverified**, not passed. Runtime performance
and numerical equivalence to the GH binaries are also unverified. The three
benchmarks remain **partial** in the manifest for those broader acceptance goals.

### Acceptance boundary

| Criterion | B3 | B4 | B5 |
|---|---|---|---|
| Separate project, original model preserved | Pass | Pass | Pass |
| Modelling rules and traversal authored in MT | Pass | Pass | Pass |
| Small top-level graph of real MT declarations | 3 calls | 3 calls | 5 calls |
| Typed nested data, explicit matching/boundary policy | Pass | Pass | Pass |
| Native executable geometry and independent checks | Pass: curves/joint solids | Pass: planar faces/areas | Pass: bilinear patch, normals, through-point B-splines |
| Source draft/save/reload and binding round-trip | Pass | Pass | Pass |
| 3D preview, selection and source provenance | Pass | Pass | Pass |
| Local parameter variants | Pass | Pass | Pass |
| Arbitrary GH trees / all surface types | Unsupported | Unsupported | Unsupported |
| Rhino/GH numerical comparison and timed efficiency | Pending | Pending | Pending |

Immediate user check: open the three new project files, compare the compact node
view with Source, change one count and one geometric parameter, select a generated
item in 3D, and Undo/Redo. If that review succeeds, the next engineering step is
to repair the older workflow-suite failures and establish saved GH reference
outputs/timings before broadening surface/tree support. ThreeSectionWingLoft stays
paused. No commit or push was performed.

Evidence: `output/b3-b5-regression-final.log`,
`output/b3-b5-final-identity-kg-tests.log`,
`output/b3-b5-kg-visualization-test.log`, `output/b3-b5-full-suite.log`,
`output/b3-b5-failure-comparison.json`, `output/b3-b5-language-audit.json`,
`output/b3-b5-ui-build.log`, and browser screenshots under `output/b3-*`,
`output/b4-*`, `output/b5-*`, `output/kg-algorithm-section.png`.

# B2–B5 reference implementations and test goals

2026-10-29 update: B3, B4 and B5 now have actual independent MT projects and
executable local acceptance tests. See [the implementation, limits and review guide](B3_B5_IMPLEMENTATION.md).
The earlier proposals below retain the goals; numerical Rhino/GH comparison is
still pending. ThreeSectionWingLoft remains paused.


2026-10-27 priority update: defer ThreeSectionWingLoft and progress through B2 → B3 → B4 → B5. B2 now has an executable local implementation: [report](B2_SIMPLE_TRUSS_IMPLEMENTATION.md). B3–B5 remain pending with skipped acceptance placeholders. The goals below remain the reference acceptance plan.

The links below are McNeel's downloadable Grasshopper reference definitions. Their official tutorial pages were checked. The binary GH definitions have not been executed or numerically compared with MT. Proposed MT implementations should be separate projects, each with reusable project-specific MT helpers and general Collections/Geometry library additions where appropriate.

## B2: Simple truss — ordered patterns and multiple public outputs

[GH definition](https://developer.rhino3d.com/guides/grasshopper/gh-algorithms-and-data-structures/data-structures/Tutorial-2-5-3-Simple-truss.gh) · [official tutorial, section 2.5.3](https://developer.rhino3d.com/guides/grasshopper/gh-algorithms-and-data-structures/data-structures/#25-tutorials-data-structures)

MT project: `B2SimpleTruss`.

Prove that MT authors the subdivision, alternating selection, displacement and ordered connectivity, and exposes beams and joints separately. The current fixture's spanCount=8 must be explicitly reconciled with the tutorial's run count R: the tutorial divides into 2R intervals. Do not silently equate runs with subdivision intervals.

Planned nominal test: eight runs, 8 m baseline, 2 m height, 0.08 m joint radius. Using the tutorial's subdivision rule gives 17 ordered joint locations. Check odd/even selection, endpoint inclusion, exact beam endpoints and ordering, no zero-length or duplicate beam segments, and genuine native joint spheres. Beam curves and joint solids/surfaces must have explicit directly connectable output ports and independent visibility/inspection. Selecting zero-based joint 6 must reveal its inputs, MT expression and generated identity.

Vary run count, length, height and radius; test the minimum supported count and invalid values. Record whether beam counts describe polylines or their constituent segments. Establish native sphere radius/bounds/validity and curve measurements independently of the preview.

## B3: Sloped roof — reuse and structured collections

[GH definition](https://developer.rhino3d.com/guides/grasshopper/gh-algorithms-and-data-structures/advanced-data-structures/Tutorial-3-7-1-Sloped-roof.gh) · [official tutorial, section 3.7.1](https://developer.rhino3d.com/guides/grasshopper/gh-algorithms-and-data-structures/advanced-data-structures/#37-tutorials-advanced-data-structures)

MT project: `B3SlopedRoof`.

Reuse the actual B2 truss MT. Test the current fixture of five trusses, eight runs per truss and 2 m spacing, with an explicitly declared deterministic height law. Verify positions, heights, correct corresponding-point connections between neighboring trusses and stable per-truss output identities.

Preserve branch/row structure through repeated calls and transpose. For five trusses with 17 joint locations each, test that transpose converts a 5×17 layout to 17×5 without losing identity or swapping coordinates. Changing either count must regenerate connections without linking unrelated rows. Ports must show branch shape/counts, and selecting one member must identify both its truss and local member.

## B4: Diagonal triangles — grid neighborhoods and native faces

[GH definition](https://developer.rhino3d.com/guides/grasshopper/gh-algorithms-and-data-structures/advanced-data-structures/Tutorial-3-7-2-Diagonal%20triangles.gh) · [official tutorial, section 3.7.2](https://developer.rhino3d.com/guides/grasshopper/gh-algorithms-and-data-structures/advanced-data-structures/#37-tutorials-advanced-data-structures)

MT project: `B4DiagonalPanels`.

Test relative grid addresses and MT-authored A/B/C point grouping, closure and displacement. Specify whether rows/columns count points or cells. With a 4×5 point grid and one triangle per valid diagonal neighbor pair, the planned expected count is 12 native faces at 0.25 m offset.

Verify exact corner addresses, valid nondegenerate planar faces, native area/bounds and independent triangle-area calculations. Test a 2×2 point grid, asymmetric grids, count/offset changes and degenerate input. No last-row/last-column wrapping, dangling references, duplicate panels or wrong diagonals. Selecting a panel must expose all three source addresses and the offset law. A closed outline alone does not satisfy the surface test.

## B5: Woven curves — interpolation, alternation and surface normals

[GH definition](https://developer.rhino3d.com/guides/grasshopper/gh-algorithms-and-data-structures/advanced-data-structures/Tutorial-3-7-5-Weaving.gh) · [official tutorial, section 3.7.5 and expanded solution](https://developer.rhino3d.com/guides/grasshopper/gh-algorithms-and-data-structures/advanced-data-structures/#37-tutorials-advanced-data-structures)

MT project: `B5WovenCurves`.

Test the current 7×9 point-grid fixture with 0.1 m offset: expect seven row curves and nine column curves. Verify genuine native interpolation through each ordered point list, interpolation tolerance, curve direction, intended over/under pattern and the phase relationship between both curve families. Test odd/even and asymmetric grid dimensions, transpose, reversal and count changes.

Then test the normal-driven variation on a tilted and a curved native surface. Displacement must follow each sampled local surface normal with the correct magnitude and sign. Points, UV samples, normals and generated curve indices must remain matched through reordering. A world-Z displacement or two-endpoint Hermite approximation does not pass this variant. Each curve must retain its ordered source-point provenance.

## Shared acceptance gates

1. Modelling intent, laws, ordering and connectivity are reviewable MT source. Python provides generic language/kernel operations. Saved MT-only edits must demonstrably change actual geometry.
2. Public inputs/outputs are explicit and typed. Item/list/structured shape and matching policy are inspectable. Incompatible connections fail clearly; there is no silent repeat-last or flattening.
3. Configure, Node and 3D edits generate MT drafts. Test Undo/Redo, save/reopen, stale-source conflicts and the exact preview payload. The canvas is a projection, not a second durable model.
4. Test native topology, coordinates, dimensions and measurements independently from rendered pixels. Unsupported/missing-backend paths must not fabricate executable results.
5. Verify compact default graphs, direct port connections, separate output inspection/visibility, generated-object selection/provenance and nonblank framed desktop/mobile previews.
6. Record root and project-wide authored calls, shared library additions and generated geometry separately. Compare against the GH reference under fixed inputs when a Rhino/GH run is available. Do not claim numerical equivalence or faster execution solely from fewer visible nodes.

Immediate implementation target: B3, using B2's actual Truss MT and explicit output contracts. Structured grid work then supports B4 and B5.

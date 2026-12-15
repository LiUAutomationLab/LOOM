# Fillet classes in full

Moved out of the solid-fillet-edges body (2026-12-09). Every class takes `solid` and replaces it (use the fillet module's `.solid` downstream); points in `at`, `atA`, `atB` must lie on the edge or face meant.

## Which fillet
- **FilletEdges**: one radius on many edges. `selector` takes words, not names: `all` (the default), `straight`, `circular`, `holes`, comma-separated for a union. To round particular edges, give a point on each in `at` (and `except` to leave some out). A tangent chain of edges is rounded together unless `tangentChain = false`. `continuity "G2"` gives a curvature-smooth blend instead of the default tangent one (`G1`).
- **FilletEdgesVariable**: a taper: `radius` at the start of each edge to `endRadius` at its end. Same `selector` / `at` / `except` as FilletEdges.
- **FilletMultiRadius**: a different radius per edge in ONE fillet, so the blends meet properly at a shared corner. `at` names the edges (a point on each), `radii` gives the radius for each, in the same order. Better than several FilletEdges in a row when the edges share corners.
- **FilletBetweenFaces**: name the two faces instead of the edge: a point on each (`atA`, `atB`); the edges they share get `radius`. The faces must touch along an edge.
- **FilletFullRound**: a point on a flat strip between two parallel side faces (`at`); the strip becomes one half-round, its radius set by the strip's width (no radius input).
- **FilletSetback**: three or more edges meeting at a corner: `radius` on the edges and the corner blend set back along each by `setback`, giving one smooth corner patch. `setback` larger than `radius`.
- **FilletLaw**: a radius that varies along the edge: `radii` spread from start to end (two values taper, three or more swell or waist), or placed at `positions` (0 to 1). `shape` picks the cross-section (`rational` is a true circular arc).

## Inputs that matter
- `solid`: the body to round; the result replaces it (use `.solid` of the fillet module downstream).
- Lengths take any unit: `5 mm`, `0.005 m`.
- Points in `at`, `atA`, `atB` must lie on the edge or face meant (a PointXYZ module, or a pick in the 3D view).

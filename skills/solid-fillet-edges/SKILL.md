---
name: solid-fillet-edges
description: Round the edges of a solid: one radius, a taper, a radius per edge, between two faces, a full round, a set-back corner, or a radius law. Use when edges of a solid must be rounded, beyond the fillets drawn into a sketch.
when: [round edges, fillet corners, soften edges, variable radius, face fillet, full round, setback fillet, radius law]
tools: [mt.grammar, mt.describe_class, sketch.solve, draft.insert, draft.state, draft.measure, skill.read]
uses: [part-modelling]
checks: [model.builds, geometry.mass.volume, model.tree_style]
---
# Rounding the edges of a solid

## Sketch fillet or edge fillet
- Corners you see in the **plan of the sketch** (a plate's rounded corners, a slot's ends) go **in the sketch**: `fillet f1 base.p3 10mm`
  (skill sketch-language). One extrude then carries them; no fillet step.
- Edges that only exist **after** the extrude (the top edges of a block, where a boss meets a plate, a hole's rim) take a fillet
  feature from this skill.
- **Last**, after the features whose edges they round, **largest radius first**: a fillet before a cut is cut away again, and a small
  fillet first can stop a large one from fitting.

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

## Check afterwards
- It builds: a radius larger than a face next to the edge, or than half a strip, makes the fillet fail. Reduce it, or round fewer edges.
- The volume went down a little (rounding removes material) and the right edges are round: look in 3D, or `draft.measure`.
- With `selector "all"` on a body with holes, the hole rims are rounded too; use `straight` or `at` if they should stay sharp.

## Worked example

`examples/example.mt`: a 50 mm cube from one sketch, extruded, every edge rounded at 5 mm by one FilletEdges (`selector "all"`).
Volume 121948 mm3: 125000 minus about 3050 mm3 taken off the twelve edges and eight corners.

## Checks before finishing

- `model.builds`: no warnings (a failed fillet is a warning naming the edge).
- `geometry.mass`: each straight edge rounded at r over length L removes (1 - pi/4) r^2 L (0.2146 r^2 L), a little less where three
  rounded edges meet. One 100 mm edge rounded at 5 mm takes off 0.2146 x 25 x 100 = 53.7 mm3.
- `model.tree_style`: 0 issues (one fillet over the edges, not one per edge with the same radius).

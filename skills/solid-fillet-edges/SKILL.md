---
name: solid-fillet-edges
description: Round or chamfer the edges of a solid after it is extruded: FilletEdges or ChamferEdges on edges chosen by selector words or points, and the special fillets (taper, a radius per edge, between two faces, full round, set-back corner, radius law). Use when edges of a solid must be filleted, rounded, chamfered or broken. Not for corners seen in the plan of a sketch (a plate's rounded corners go in the sketch as fillet statements, skill sketch-language).
when: [round edges, rounded edges, fillet corners, fillet edge, fillet edges, chamfer edge, chamfer edges, chamfer hole, chamfer corner, break edge, edge break, sharp edge, soften edges, variable radius, face fillet, full round, setback fillet, radius law, add fillet, add chamfer, radius on edges]
says: [a fillet between, radius on all, radius on the]
unless: [fillet weld, fillet welds]
tools: [mt.grammar, mt.describe_class, sketch.solve, draft.insert, draft.state, draft.measure, skill.read]
uses: [part-modelling]
checks: [model.builds, geometry.mass.volume, model.tree_style]
---
# Rounding and chamfering the edges of a solid

## Sketch fillet or edge feature

- Corners seen in the **plan of the sketch** (a plate's rounded corners, a slot's ends) go **in the sketch**: `fillet f1 base.p3 5mm`.
  One extrude then carries them; no fillet step.
- Edges that exist only **after** the extrude (the top edges of a block, a hole's rim, where a boss meets a plate) take a step
  from this skill.
- **Last**, after the features whose edges they round, **largest radius first**: a fillet before a cut is cut away again.

## The method

1. Pick the class: one radius on many edges `Geometry.Operations.FilletEdges` (`solid`, `radius`, `selector`, `at`, `except`);
   a 45 degree chamfer `Geometry.Operations.ChamferEdges` (`solid`, `distance`, `selector`, `at`, `except`); a chamfer by
   distance and angle `ChamferEdgesAngle` (`distance`, `angle`).
2. Choose the edges with `selector` words, comma separated: `all` (default), `straight`, `circular`, `holes` (rims of bores and
   slots), `convex`, `concave`, `parallel-x`, `parallel-y`, `parallel-z`, `top`, `bottom` (edges at the top or bottom of the part).
   For particular edges give a point on each in `at`; leave some out with `except`.
3. One step for all edges of the same size: never one fillet per edge with the same radius.
4. Feed the result on: the next step reads `fillet.solid`, and the part's output names the last step.

The other fillets (FilletEdgesVariable taper, FilletMultiRadius, FilletBetweenFaces, FilletFullRound, FilletSetback, FilletLaw) and
their inputs: `skill_read solid-fillet-edges` with `reference=fillets`.

## Mistakes to avoid

- A radius larger than a face next to the edge, or than half a strip: the fillet fails (a build warning naming the edge). Reduce it.
- A pick in `at` rounds the whole tangent run it belongs to (a slot's straight sides and round ends together): set
  `tangentChain = false` to round only that edge, and count the run's edges before you check the volume.
- `selector "all"` on a part with holes rounds the hole rims too; use `top`, `straight` or `at`.
- A box minus a cylinder to "round" an edge: use the fillet feature.

## Worked example

`examples/example.mt`: a 50 mm cube from one sketch, extruded, every edge rounded at 5 mm by one FilletEdges (`selector "all"`).
Volume 121948 mm3: 125000 minus about 3050 mm3 taken off the twelve edges and eight corners.

## Check before you finish

Run each with `draft_measure` (design agent) or `measure` (Chat).
- `model.builds`: no warnings (a failed fillet is a warning naming the edge).
- `geometry.mass`: each straight edge rounded at r over length L removes (1 - pi/4) r^2 L (0.2146 r^2 L); a 45 degree chamfer of
  distance c removes c^2 L / 2. One 100 mm edge rounded at 5 mm takes off 53.7 mm3.
- `model.tree_style`: 0 issues (one fillet over the edges, not one per edge).

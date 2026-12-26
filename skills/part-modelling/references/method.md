# Part modelling: the sins, names and worked examples

Detail moved out of the part-modelling body (2026-12-09) so that the body and its first worked example fit the opening message of a
new-part run (`CREATE_SKILL_CAP` in `mtstudio/harness/design_agent.py`).

## The sins: what model.tree_style flags

- **An outline built from solids**: unions of Box, Cylinder, Sphere, Cone or Wedge to make one shape. Sketch the outline instead.
- **Cutting with primitive solids**: a Box or Cylinder subtracted to make a pocket or hole. Sketch the cut, or use a hole feature.
- **A torus as a bend**: a bent bar is a BentTube or a Sweep, not a ring cut in half.
- **Copied features**: the same hole, cut or fillet repeated with the same settings. Make one and mirror or pattern it; for holes,
  sketch the centres as points and use one IsoHoleSeries.
- **No driving parameters**: every number typed into the steps. Put the numbers that matter in `parameters`.

Primitives are fine when they ARE the part's stock: a Box block that is then machined, a Cylinder bar that is then turned.

## More classes

| Feature | MT class |
|---|---|
| Plain holes at several points | `Geometry.Operations.HoleAtPoints` (`at = [p1.point, p2.point]`) |
| Several holes in one sketch | circles in the sketch, one `ExtrudeCutThroughAll` |
| Mirror across two planes (four corners) | two `MirrorFeature` in a chain |
| Grid of a feature | `LinearFeaturePattern` with `count2`, `spacing2` |
| Bent tube with a shaped section | `Geometry.Solids.ShapedTube` |
| Through sections on `OffsetPlane`s | `Geometry.Solids.LoftSketches` |
| Round or chamfer edges | `Geometry.Operations.FilletEdges` / `ChamferEdges` (skill solid-fillet-edges) |

## Names

Name each module for what it is to the part: `plateOutline`, `plate`, `boltHole`, `holesLeftRight`, `liftingBar`, `padEye`.
Not `box1`, `union3`, `plate0..plate4`. The last module is the part.

## Worked examples

- `examples/l_bracket.mt`: one L section on the side plane extruded once, one hole feature, six driving parameters. 3 features.
  `geometry.mass` reads 71214.6 mm3; the hole step takes off a little under 800 mm3, about one 10 mm hole through 10 mm.
- `examples/pad_eye.mt`: a plate with four countersunk M4 holes and a welded U bar. Plate from one sketch (rectangle + 4 fillets),
  one HoleWizard hole mirrored across YZ then XZ, a BentTube bar on 4 points, one union: 7 features and 10 parameters, where a
  primitives-and-booleans build of the same part takes 37 steps and 10 tree_style issues. Volume 2964.3 mm3.
- `examples/sweep_handle.mt` and `examples/loft_duct.mt`: a swept handle and a lofted duct (reference sweeps-and-lofts).
- `../design-intent/examples/motor_mount.mt`: holes placed the other way: the four screw centres as points in a sketch on the top
  face (an OffsetPlane at the thickness), dimensioned from the origin O by one spacing parameter, and one IsoHoleSeries at them.
  Point statements take numbers only; drive them with `dim dx O s1 #0` / `dim dy O s1 #0` (dx, dy measure from the first point to
  the second, so a point left of O is `dim dx s2 O #0`).

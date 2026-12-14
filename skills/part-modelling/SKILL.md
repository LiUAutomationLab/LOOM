---
name: part-modelling
description: Build a part the way an engineer does: intent and process first, one base feature from a sketch, named features, mirror and pattern repeats, fillets last. Use for any single part built from sketches and features, as the method the process skills (machined, turned, sheet metal, moulded) build on.
when: [design a part, new part, part from scratch, plate with holes, bolt holes, countersunk holes, bracket, pad eye, sketch, sketches, extrude, extrude cut, cut through all, union, boss, closed outline, closed profile, pocket, standard plane, empty model, from scratch, hole pattern, sweep, swept, loft, lofted, handle, grab handle, duct, bottle, taper, tapers, tapered, transition piece]
tools: [mt.grammar, mt.describe_class, mt.find_class, mt.find_usage, sketch.solve, draft.insert, draft.state, draft.measure, draft.verify, skill.read]
checks: [model.builds, geometry.mass.volume, model.tree_style, sketch.validity]
uses: [sketch-language, design-intent, check-against-description]
---
# Modelling a part the way an engineer does

A part's tree is read by people. Each step should be a feature an engineer would name ("base plate", "bolt holes", "lifting bar"),
in the order the part would be made. A tree of boxes, cylinders and booleans can have the right volume and still be wrong: nobody can
read it, change it or make it. `model.tree_style` checks this and names what to change.

## The method: eight steps, in order

1. **Intent and process first** (skill design-intent): what the part does, what it connects to, how it is made (machined, sheet metal,
   weldment, turned, cast, printed). Write it in `naturalLanguage` and a comment at the top before any module.
2. **Origin on the symmetry**: put the origin where the part is symmetric (centre of a plate, axis of a turned part), so features
   can be mirrored and the numbers stay simple.
3. **Driving parameters**: the few numbers that matter go in `configuration` (`parameter Length width ... default 30 mm;`) and the
   features read them (`inputs.width`, and in a sketch `dimensions = [inputs.width, ...]` with `#0` in the statements).
4. **Base feature**: the profile that shows most of the part, sketched ONCE on the plane it lies in and extruded (or revolved for a
   turned part). An L bracket is one L section extruded, not two boxes and a union. A rounded plate is one rectangle with four
   fillets, not boxes and corner cylinders.
5. **Add and remove named features**: bosses and pockets from sketches (ExtrudeClosedProfile + union, ExtrudeCut), holes as hole
   features, ribs as ribs. Each feature sits on the body before it.
6. **Repeat by mirror or pattern, never by copying**: make one hole, then MirrorFeature across the symmetry planes or a
   LinearFeaturePattern / CircularFeaturePattern. Copies of the same step with the same settings are a sin.
7. **Dress-up last**: fillets and chamfers after the features they round, largest radius first.
8. **Check**: `draft.verify` / `draft.measure`: it builds, the volume is the hand estimate, `model.tree_style` shows 0 issues.

## Which class for which feature

| Feature an engineer names | MT class |
|---|---|
| Base or boss from an outline | `Geometry.Sketches.Sketch` + `Geometry.Solids.ExtrudeClosedProfile` (ExtrudeSymmetric for mid-plane) |
| Turned shape | Sketch of the half section + `Geometry.Solids.RevolveProfile` |
| Pocket, slot, cut-out | Sketch + `Geometry.Operations.ExtrudeCut` (depth) or `ExtrudeCutThroughAll` |
| Standard hole (clearance, counterbore, countersink, tapped) | `Geometry.Hardware.HoleWizard` (one point) |
| The same standard hole at several points | the centres as `point` statements in a Sketch on the face, `Geometry.Sketches.SketchPoints` (`plane` = the sketch's plane), then ONE `Geometry.Hardware.IsoHoleSeries` with `at = points.points` |
| Plain holes at several points | `Geometry.Operations.HoleAtPoints` (`at = [p1.point, p2.point]`) |
| Several holes in one sketch | circles in the sketch, one `ExtrudeCutThroughAll` |
| Mirror a feature | `Geometry.Operations.MirrorFeature` (`feature`, `plane`); chain two for four corners |
| Row or grid of a feature | `Geometry.Operations.LinearFeaturePattern` (`count`, `spacing`, `count2`) |
| Ring of a feature | `Geometry.Operations.CircularFeaturePattern` |
| Rib | `Geometry.Solids.Rib` |
| Hollow part | `Geometry.Operations.ShellSolid` |
| Bent bar or tube | `Geometry.Weldments.BentTube` (points + bend radius; wall 0 is a solid rod), or `Geometry.Solids.ShapedTube` / `Sweep` along a path |
| One section along a path (handle, rail, channel) | `Geometry.Solids.Sweep`: `profile` from a sketch, `path` a `Geometry.Curves.RoundedPolyline` |
| Through sections (duct, transition, hull, non-round bottle) | `Geometry.Solids.LoftSketches`: a sketch per section on `OffsetPlane`s |
| Round or chamfer edges | `Geometry.Operations.FilletEdges` / `ChamferEdges` (skill solid-fillet-edges) |
| Weld two bodies | `Geometry.Boolean.BooleanUnion` of the finished bodies |

Use `mt.describe_class` for a class's inputs before using it. How to write sketches and extrudes: skill sketch-language.

**Swept and lofted parts** (handles, ducts, bottles, rails) are built the same way, with a different base feature: decide the
section(s) and the path, sketch each once, one Sweep or loft makes the body, then holes, shell and fillets. Which class fits which
shape, how to give the path, and the hand volume (area x path length, the frustum rule) are in the reference file sweeps-and-lofts
(`skill_read part-modelling` with `reference=sweeps-and-lofts`); worked examples `examples/sweep_handle.mt` and `examples/loft_duct.mt`.

## The sins: what model.tree_style flags

- **An outline built from solids**: unions of Box, Cylinder, Sphere, Cone or Wedge to make one shape. Sketch the outline instead.
- **Cutting with primitive solids**: a Box or Cylinder subtracted to make a pocket or hole. Sketch the cut, or use a hole feature.
- **A torus as a bend**: a bent bar is a BentTube or a Sweep, not a ring cut in half.
- **Copied features**: the same hole, cut or fillet repeated with the same settings. Make one and mirror or pattern it; for holes,
  sketch the centres as points and use one IsoHoleSeries.
- **No driving parameters**: every number typed into the steps. Put the numbers that matter in `configuration`.

Primitives are fine when they ARE the part's stock: a Box block that is then machined, a Cylinder bar that is then turned.

## Names

Name each module for what it is to the part: `plateOutline`, `plate`, `boltHole`, `holesLeftRight`, `liftingBar`, `padEye`.
Not `box1`, `union3`, `plate0..plate4`. The last module is the part.

## Worked examples

- `examples/l_bracket.mt`: one L section on the side plane extruded once, one hole feature, six driving parameters. 3 features.
  Volume = 80*40*10 + 80*10*50 - pi*5^2*10 = 71214.6 mm3.
- `examples/pad_eye.mt`: a plate with four countersunk M4 holes and a welded U bar. Plate from one sketch (rectangle + 4 fillets),
  one HoleWizard hole mirrored across YZ then XZ, a BentTube bar on 4 points, one union: 7 features and 10 parameters, where a
  primitives-and-booleans build of the same part takes 37 steps and 10 tree_style issues. Volume 2964.3 mm3.
- `../design-intent/examples/motor_mount.mt`: the other way to place holes: the four screw centres as points in a sketch on the
  top face (an OffsetPlane at the thickness), dimensioned from the origin O by one spacing parameter, and one IsoHoleSeries at them.
  Point statements take numbers only; drive them with `dim dx O s1 #0` / `dim dy O s1 #0` (dx, dy measure from the first point to
  the second, so a point left of O is `dim dx s2 O #0`).

## Checks before finishing

- It builds and is one solid (`model.builds`).
- Its volume matches your hand estimate (`geometry.mass`). Work the estimate from the part's features (outline area x thickness,
  minus holes); the estimate is for checking only, not a recipe for the tree.
- `model.tree_style` shows 0 tree issues, and every feature step is something you could name to an engineer.
- `sketch.validity`: every sketch solves and closes.

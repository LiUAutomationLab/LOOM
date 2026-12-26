---
name: part-modelling
description: Build one solid part from sketches and features the way an engineer does: one base outline sketched and extruded, named features, holes as hole features, mirror and pattern for repeats, fillets last. Use for any new single part (plates, brackets, blocks, handles, ducts) and as the method the process skills build on. Not for changing a model that exists (model-editing), assemblies of several parts (assembly-structure), or a part whose process is named (machined, turned, sheet metal, moulded, welded: their own skills).
when: [design a part, new part, part from scratch, plate with holes, bolt holes, countersunk holes, bracket, pad eye, sketch, sketches, extrude, extrude cut, cut through all, union, boss, closed outline, closed profile, pocket, standard plane, empty model, from scratch, hole pattern, circular pattern, linear pattern, bolt circle, mirror, sweep, swept, loft, lofted, handle, grab handle, duct, bottle, taper, tapers, tapered, transition piece, flat plate, plate with slot, holes of different sizes, rib, spar, stiffener, stiffening]
tools: [mt.grammar, mt.describe_class, mt.find_class, mt.find_usage, sketch.solve, draft.insert, draft.state, draft.measure, draft.verify, skill.read]
checks: [model.builds, geometry.mass.volume, model.tree_style, sketch.validity]
kinds: [part]
uses: [sketch-language, design-intent, check-against-description]
---
# Modelling a part the way an engineer does

Each step in the tree is a feature an engineer would name ("base plate", "bolt holes"), in the order the part is made. A tree of
boxes, cylinders and booleans can have the right volume and still be wrong: `model.tree_style` flags it.

## The method: eight steps, in order

1. **Intent first** (skill design-intent): what the part does, what it bolts to, how it is made. One comment block at the top.
2. **Origin on the symmetry** (centre of a plate, axis of a round part), so features mirror and numbers stay half-sizes.
3. **Parameters**: the 2-8 numbers that matter go in `parameters` (`parameter Length width domain [10 mm,1 m] default 60 mm;`);
   steps read `inputs.width`, a sketch reads them through its `sizes = [width = inputs.width, ...]` and says `width` in its statements. A sheet's global variables (sizes
   several features share) are these: with the part tools, `draft_apply parameter.add {name, type: Length, default: 12 mm}` first,
   then `part_sketch(..., sizes=["pitch = inputs.pitch"])` and `pitch` in the statements.
4. **Base feature**: the outline that shows most of the part, sketched ONCE on its plane, extruded once. **Choose that plane first**, the
   way the part stands in use, so nothing is turned afterwards: a plate or a part seen best from above on XY, extruded up (+z); an L,
   a step or a profile seen best from the front on XZ (u = x, v = z), extruded along y; a turned part revolved on XZ about the z axis.
   Never sketch on one plane and then rotate the body into place. **The part rests on the ground**: its base on z = 0, everything at
   z >= 0 (a front outline drawn from v = 0 up, not centred on the origin); centre it in x and y only. An L bracket is one L
   section extruded; a rounded plate is one rectangle with four `fillet` statements. Circles inside the outline are through holes.
5. **Named features on that body**: pockets and slots (sketch + `ExtrudeCut` / `ExtrudeCutThroughAll`), bosses (sketch +
   `ExtrudeClosedProfile`), standard holes (`HoleWizard`, or `IsoHoleSeries` at sketched points).
6. **Repeats by mirror or pattern, never copies**: one feature, then `MirrorFeature` or `LinearFeaturePattern` / `CircularFeaturePattern`
   (part tools: `part_pattern`, `part_mirror`; a boss is `part_extrude(..., onto=body)`); in a sketch, a `pattern` statement.
7. **Fillets and chamfers last**, largest first (skill solid-fillet-edges).
8. **Check** (list below), then stop.

Make the first feature within your first few calls: the worked example below is the pattern to copy; this skill is already in your
message, so do not read it again with skill_read.

## Which class for which feature

| Feature | MT class (inputs) |
|---|---|
| Outline extruded | `Geometry.Sketches.Sketch` (`plane`, `entities`, `dimensions`) + `Geometry.Solids.ExtrudeClosedProfile` (`profile`, `plane`, `distance`); `ExtrudeSymmetric` from a mid plane |
| Plane above the base | `Geometry.Planes.OffsetPlane` (`plane`, `distance`) |
| Pocket, slot, cut-out | `Geometry.Operations.ExtrudeCut` (`solid`, `profile`, `plane`, `distance`) or `ExtrudeCutThroughAll` |
| One standard hole | `Geometry.Hardware.HoleWizard` (`solid`, `at`, `size` "M6", `kind` simple / counterbore / countersink) |
| The same hole at several points | `point` statements in one Sketch, `Geometry.Sketches.SketchPoints` (`plane`), ONE `Geometry.Hardware.IsoHoleSeries` (`at = points.points`) |
| Mirror, row, ring | `Geometry.Operations.MirrorFeature` (`feature`, `plane`); `LinearFeaturePattern` (`count`, `spacing`); `CircularFeaturePattern` (`count`, `axis`) |
| Turned shape | half-section Sketch + `Geometry.Solids.RevolveProfile` (`profile`, `axis`) (skill turned-part) |
| Rib, shell | `Geometry.Solids.Rib`; `Geometry.Operations.ShellSolid` (`thickness`, `open`) |
| Bar bent through points | `Geometry.Weldments.BentTube` (`points`, `diameter`, `wall` 0 = solid, `radius`) |
| One section along a path; sections in a row | `Geometry.Solids.Sweep` (`profile`, `path`); `Geometry.Solids.LoftSketches` (`profiles`) |
| Join finished bodies | `Geometry.Boolean.BooleanUnion` |

Read a class's inputs once with `mt.describe_class` before inserting it. Sketch statements: skill sketch-language. Sweeps and lofts
(class per shape, path, hand volume): `skill_read part-modelling` with `reference=sweeps-and-lofts`. The sins `model.tree_style` flags,
naming, and the worked examples in words: `reference=method`.

## Mistakes seen in runs

- `circle NAME C R` takes the RADIUS: an 8 mm hole is `circle h c 4mm`. Bare numbers in a sketch are metres; write `mm`.
- Boxes and cylinders unioned or subtracted to make an outline or a hole: sketch the outline; use a hole feature.
- Sketching again and again without extruding: when a sketch is refused, copy the hint's statements and the worked example.
- Copies of the same hole step: one hole, then a pattern or mirror; or one IsoHoleSeries at sketch points.

## Check before you finish

Run each with `draft_measure` (the same tool is `measure` in the Chat; either name works); a person can rerun any with `/check <id>`.
- `model.builds`: it builds, no warnings, one solid.
- `geometry.mass` after each feature: the base gives the most; each cut takes off about the material it removes.
- `model.tree_style`: 0 issues. `sketch.validity`: every sketch closes and solves.
- Feature by feature against the task (skill check-against-description, `part.probe`): each hole on the right axis and place.
For one narrow question you cannot answer with one evaluator (which step makes this face?), ask the helper sub-agent
(`agent_delegate` or `ask_helper`).

---
name: machined-part
description: Model a part machined from plate, bar or block (milled, drilled, CNC): the profile that shows most of it extruded once, then pockets, bores, holes and chamfers as the machinist would cut them. Use when the part is milled, drilled or CNC-machined from plate, bar or block: brackets, blocks, mounting plates.
when: [machined, machining, milled, milling, cnc, machined from plate, machined from bar, bearing block, mounting plate, clamp block, aluminium block, steel block, drilled block, drilled plate, counterbored holes]
tools: [mt.describe_class, mt.find_class, sketch.solve, draft.insert, draft.verify, draft.measure, skill.read]
checks: [model.builds, geometry.mass.volume, model.tree_style, sketch.validity, part.shape]
uses: [part-modelling, sketch-language]
---
# A machined part: one profile extruded, then the cuts in machining order

A machined part starts as stock (plate, bar or block) and every feature is material taken away. Model it as the finished outline, not
as the stock, unless the stock really shows: the tree then reads as the machining operations.

## The method

1. **Pick the view that shows most of the part** (the side with the bore, the plan of the plate) and sketch that profile once, with its
   through features (a bore that runs right through, a slot) in the same sketch. Origin on the symmetry: the mid plane, the bore axis.
2. **Extrude it**: `ExtrudeClosedProfile` one way, or `ExtrudeSymmetric` from the mid plane when the part is symmetric about it.
3. **Pockets, steps and reliefs**: a sketch on the face they start from, `Geometry.Operations.ExtrudeCut` (`distance` deep) or
   `ExtrudeCutThroughAll`. One sketch can hold several pockets of the same depth.
4. **Holes**: the centres as points in a sketch on the face the drill enters (an `OffsetPlane` at the face's height), `SketchPoints`,
   then ONE `Geometry.Hardware.IsoHoleSeries` with the standard size and kind (simple, counterbore, countersink). Blind tapped holes
   are `Geometry.Hardware.IsoTappedHoleSeries` (`size`, `depth`, `point = "118"`); the tap drill and thread come from the size. A
   single hole is `HoleWizard`. Never a cylinder subtracted.
5. **Edge breaks last**: `ChamferEdges` / `FilletEdges` on the edges a machinist would break (skill solid-fillet-edges).

## What not to do

- A block of stock with boxes and cylinders subtracted, when the outline could be sketched: `model.tree_style` flags cutting with primitives.
- A hole made by hand (cylinder + difference) where a standard hole exists: the hole table, the BOM and the drawing lose it.
- A pocket cut twice where one sketch of two regions would do.

## Worked example

`examples/bearing_block.mt`: a bearing block. The side profile with the Ø22 bore is sketched on the XZ mid plane and extruded both ways
(`ExtrudeSymmetric`), a 2 mm relief is cut across the underside, and two counterbored M6 holes are one IsoHoleSeries at two sketched
centres on the top face. Eight parameters, six feature steps, volume 44069.7 mm3 worked out from the features.

## Checks before finishing

- `model.builds`: it builds, no warnings, one body.
- `geometry.mass`: the volume is your hand estimate (the profile's area x its length, minus pockets, minus each hole as pi r^2 x depth).
- `part.shape`: `holes` is the number of holes the task asks for, and the box sides are the stock sizes.
- `model.tree_style`: 0 issues (no primitives cut away, no copied holes); `sketch.validity`: every sketch closes.

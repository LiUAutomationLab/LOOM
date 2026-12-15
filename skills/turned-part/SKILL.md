---
name: turned-part
description: Model a part turned on a lathe (shaft, pin, axle, bush, spacer, knob): the half section with its steps, grooves and chamfers sketched once and revolved; threads, flats and cross holes added after. Use when the part is rotationally symmetric or turned on a lathe: shafts, pins, axles, bushes, spacers, collars, rollers, pulleys, knobs. Not for a block or plate with a bore (machined-part) or a bent tube (part-modelling).
when: [turned, lathe, shaft, stepped shaft, axle, dowel pin, clevis pin, turned pin, bush, bushing, spacer, revolve, revolved, half section, rotationally symmetric, knob, collar, roller, pulley, sleeve, journal]
tools: [mt.describe_class, mt.find_class, sketch.solve, draft.insert, draft.verify, draft.measure, skill.read]
checks: [model.builds, geometry.mass.volume, model.tree_style, sketch.validity, part.shape]
kinds: [part]
uses: [part-modelling, sketch-language]
---
# A turned part: the half section, revolved once

A lathe makes every diameter, shoulder, groove and end chamfer in one setup, about one axis. The model should say the same: one
sketch of the half section (the outline above the centre line), revolved 360 degrees. Not a stack of cylinders.

## The method

1. **Sketch the half section** on a plane through the axis (XY with the axis along X, or XZ): the outline from the centre line out to
   each diameter, shoulders, grooves and the 45 degree end chamfers drawn as lines. Draw the centre line with `axis NAME P Q`; the
   sketch gives it as its `axis` output.
2. **Dimension it with the radii**: `dimensions = [inputs.diameter / 2, ...]`; every step's length and radius from a parameter.
3. **Revolve it once**: `Geometry.Solids.RevolveProfile` with `profile = section.profile` and `axis = section.axis`.
4. **Then the features a lathe does not make in the section**: a thread (`Geometry.Hardware.ThreadOnFace`, a point on the round
   face), a cross hole (`HoleWizard`), a key seat or flat (a sketch and `ExtrudeCut`), a pattern of holes in a flange
   (`IsoHoleSeries` on a bolt circle of sketch points, or `CircularFeaturePattern`).
5. **Internal shapes** (a bore, an internal groove) are part of the same section when the part is hollow; a blind bore drilled after
   is `RevolveCut` or a hole feature.

## What not to do

- A shoulder drawn as one slanted line: each step in diameter is two points at the SAME x (a vertical line), then the next
  diameter runs on (stepped-shaft eval, 2026-12-08: a slanted line gave 17698 mm3 where the shaft is 15394 mm3).
- Bare numbers in a sketch are metres (`0.04` is 40 mm): write `40mm` and the radii, not the diameters (a 20 mm step is 10 mm up).

- Cylinders unioned end to end for the steps: `model.tree_style` flags an outline built from primitives.
- A chamfer as a cone subtracted: draw it in the section.
- Revolving a full outline across the axis: the profile must stay on one side of it.

## Worked example

`examples/stepped_shaft.mt`: a stepped shaft, Ø20 body and Ø12 journal with a 1 mm end chamfer. One half section on XY (seven
lines and the centre line), revolved; an M12 thread on the journal. Volume 19083.1 mm3 worked out from the section.

## Check before you finish

Run each with `draft_measure` (design agent) or `measure` (Chat); a person can rerun any with `/check <id>`.

- `model.builds`: one body, no warnings. A profile that crosses its axis fails here: keep it on one side.
- `geometry.mass`: the volume is the sum over the steps of pi r^2 x length, minus the bore (pi r^2 x its length), minus a chamfer's
  small ring; the worked example's comment shows the sum.
- `part.shape`: the longest box side is the overall length, the other two the largest diameter.
- `model.tree_style`: 0 issues (one revolve, not stacked cylinders).

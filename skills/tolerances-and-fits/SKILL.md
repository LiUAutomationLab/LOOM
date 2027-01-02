---
name: tolerances-and-fits
description: Decide which sizes need a tolerance and how tight - the general tolerance class (ISO 2768) for every free size, an ISO 286 hole-basis fit chosen by purpose for shafts, pins, bearings and bores, and a worst-case stack-up on a chain of parts that must close - then model at nominal and record the fit where MT can hold it (hole wizard fit H7/H8/H9, clearance series) or as a part property and a note where it cannot. Use when a size must fit, slide, press, locate or leave a gap, when a fit or tolerance class is asked for, or when parts in a row must still fit together. Not for bolt clearance and thread engagement alone (fasteners-and-standard-parts) or GD&T and drawing callouts (later, with part drawings).
when: [tolerance, tolerances, toleranced, tolerancing, general tolerance, tolerance class, press fit, interference fit, clearance fit, transition fit, sliding fit, running fit, location fit, locating fit, shrink fit, stack-up, stack up, tolerance stack, worst case, bearing seat, bearing fit, dowel hole, dowel holes, reamed hole, reamed holes, shaft and hole, hole basis, tight fit, loose fit, push fit, shaft fit, housing fit]
says: [what fit, which fit, h7, g6]
tools: [draft.state, draft.measure, mt.describe_class, mt.find_class, spec.read, skill.read]
checks: [model.builds, fasteners.fit, geometry.interference, part.shape, geometry.mass.volume]
uses: [working-with-the-designer]
---
# Tolerances and fits

Drawing two parts that meet, and nobody gave the gap? `skill_read tolerances-and-fits` with `reference=starting-sizes`: gaps by how the parts are made,
seals, gears, with their sources.

Model every size at nominal and tolerance by function. A
tight tolerance costs at every part made, so each one must name the job it does.

## 1. Which sizes need their own tolerance

Ask what the size does. A free surface (outline, pocket, chamfer) takes the **general tolerance**: ISO 2768-m for machined parts,
-c for rough work, -f for small precise parts; welded frames ISO 13920. A size that **fits** another part, **locates** it (dowel
holes, bearing seats, spigots), **seals**, or sits in a **chain** whose sum matters gets its own. If you cannot name the mating part
or the chain, it is a free size.

## 2. Fits: ISO 286, hole basis

The hole is H (drilled, reamed or bored to size), the shaft carries the letter. Choose by the joint:

- **Runs or slides**: H8/f7 for shafts running in plain bearings, H7/g6 for precise guides, H11/c11 for loose pivots.
- **Locates, assembled by hand**: H7/h6.
- **Locates, light press, can come apart**: H7/k6 (bearing inner rings on turning shafts, by load k5 to m6), H7/n6.
- **Pressed, carries torque without a key**: H7/p6 (can be pressed out), H7/s6 (permanent, shrink fit).
- **Dowel pin**: an m6 pin in an H7 hole in one part, clearance in the other, so the parts still come apart.
- **Rolling bearings**: the maker's table wins. A rotating inner ring under normal load: k5 up to 18 mm bore, k6 above (m6 for
  heavy load); a stationary outer ring: H7 housing (J7 when it must locate more precisely). Given the bearing, which ring turns
  and the load, the fit is decided: answer with both fits and their limits; state what you assume (machining, axial location), ask nothing,
  not even a go-ahead: the table settles whether the ring is pressed for good.

Then work the limits (`skill_read tolerances-and-fits` with `reference=fits` has the deviations): 20 H7/g6 is a hole 0/+21 um and a
shaft -7/-20 um, so clearance 7 to 41 um. A fit that changes how the part is assembled or serviced (pressed for good, or must come
out) is the designer's call: ask that one question if nothing settles it, with your default; no second.

## 3. A stack-up, worst case

Draw the chain from one side of the gap, through each part, to the other; each link adds or subtracts. Nominal gap = sum of the adds
minus sum of the subtracts; worst-case spread = sum of the tolerances. `tolerance.stack` works it out from `rows`
(`"+50 +/-0.1 housing; -20 iso m part"`, mm) with `low_mm` and `high_mm`, or from `name`, a saved stack. Example: a housing 50.00 +/-0.10 holds three parts 20.00
+/-0.05, 19.80 +/-0.05 and 10.00 +/-0.02. Gap = 50.00 - 49.80 = 0.20, spread +/-0.22, so 0.20 +/- 0.22 = -0.02 to 0.42: the parts can
jam. Tighten the cheapest link (housing +/-0.05 gives 0.03 to 0.37), dimension from the functional face (fewer
links), or add clearance. Root-sum-square only for many links made in quantity, and say
so (`reference=stackup`).

## 4. What MT records, and the fallback

- Hole fits: the hole wizard and hole series take `fit`: normal or close (ISO 273 clearance), or H7, H8, H9 reamed. A reamed hole is
  built at the middle of its band and called out as its nominal and fit on a drawing.
- Screws: `fasteners.fit` checks clearance and engagement. A drawing sheet carries the general tolerance (ISO 2768-m by default).
- Any length parameter takes its own tolerance, before its default: `parameter Length bearingSeat tolerance "k6" default 20 mm;`. The
  drawing and the stack-up read it.
- On a face: DatumFeature, GeometricTolerance, SurfaceFinish.
- `geometry.interference` sees nominal sizes: no press fit, no stack that fails only at its limits.

## Mistakes seen

- A tight tolerance on every size.
- Modelling the clearance into the nominal (a 20.1 mm hole "for a 20 mm shaft") instead of 20 H7 with a g6 shaft.
- RSS on three links to pass a failing stack.
- Asking what the request settles, or offers as questions ("shall I record it?"): do it and say so.

## Check before you finish

Run each with `draft_measure` (a run) or `measure` (the Chat); a person reruns them with `/check <id>`.
- `tolerance.stack` for every chain you claim fits: `stack_ok` is the worst case.
- `model.builds`, `part.shape` (the holes are there), `geometry.mass` (sizes at nominal), `fasteners.fit`, `geometry.interference`.
- Each tolerance names its job; each fit has both limits worked; a stack shows its links, nominal, worst case and the fix.

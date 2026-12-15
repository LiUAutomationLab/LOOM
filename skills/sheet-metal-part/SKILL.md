---
name: sheet-metal-part
description: Model a part folded from sheet: a base flange carrying thickness, bend radius and K-factor, edge flanges and hems on its edges, holes, and the flat pattern. Use when the part is bent from sheet: brackets, trays, chassis, covers with flanges, hems or a flat pattern. Not for a moulded box with walls (moulded-part) or a pipe flange (a turned or machined part).
when: [sheet metal, sheet-metal, folded, bent sheet, press brake, flange, edge flange, hem, flat pattern, k-factor, bend allowance]
unless: [pipe flange, pipe flanges]
tools: [mt.describe_class, mt.find_class, sketch.solve, draft.insert, draft.verify, draft.measure, skill.read]
checks: [model.builds, geometry.mass.volume, model.tree_style, sketch.validity, sheet.bends, sheet.manufacturability]
kinds: [part]
uses: [part-modelling, sketch-language]
---
# A sheet-metal part: base flange, flanges on its edges, flat pattern

Sheet metal is cut flat and bent. The model has to keep one thickness, one bend radius and one K-factor everywhere, so the flat
pattern can be worked out. Use the sheet-metal features, never a shelled or extruded box: those have no bends and no flat pattern.

## The method

1. **Base flange**: the flat blank of the main face as one sketch (`rectangle ... centre O`, cut-outs as more loops) and
   `Geometry.SheetMetal.BaseFlange` with `thickness`, `bendRadius` and `kFactor` (0.44 steel, 0.5 soft aluminium) or a named `rule`.
   Every later feature takes the sheet rules from it.
2. **Edge flanges**: `Geometry.SheetMetal.EdgeFlange` with `sheet` and `at`: a point on each edge to bend, on the face the flange
   bends toward (the top face's edge bends up). Several edges with the same length and angle are one EdgeFlange with several points.
   Edge picks are plain points (`PointXYZ`); a sketch point carries its plane's direction and is read as a different edge.
3. **Hems, jogs, corner reliefs**: `Hem` (folded back 180 degrees), corner and relief options on the flange.
4. **Holes and cuts after the bends**: `IsoHoleSeries` at sketched points, `ExtrudeCutThroughAll` for cut-outs.
5. **Flat pattern**: `Geometry.SheetMetal.FlatPattern` of the finished sheet, as a second output: what the laser cuts.

## What not to do

- A box shelled to the sheet thickness, or plates unioned at the corners: no bends, no flat pattern.
- A different thickness or bend radius on one flange than on the base.
- Holes across a bend line: they tear; keep them at least 2 x thickness plus the bend radius from it.
- Flanges shorter than 4 x thickness, or an inside bend radius under the thickness: the press brake cannot make them
  (`sheet.manufacturability` warns).

## Worked example

`examples/u_bracket.mt`: a U bracket of 2 mm sheet. A 60 x 30 base flange from one sketch, two 25 mm walls as one EdgeFlange on the
two short edges, two M5 clearance holes as one IsoHoleSeries at sketched points, and the flat pattern. The expected volume is the
folded part and the flat pattern together (7070.5 + 7047.9 = 14118.3 mm3), each worked out by hand from the bend allowance.

## Check before you finish

Run each with `draft_measure` (design agent) or `measure` (Chat); a person can rerun any with `/check <id>`.

- `model.builds`: the folded part and the flat pattern build, no warnings: two bodies (the part and its flat pattern).
- `sheet.bends`: `bend_count` is the number of bends the part has (a U channel 2, a box tray 4); `smallest_radius_ratio` at least 1.
- `sheet.manufacturability`: 0 `sheet_warnings` (bend radius, flange length, holes near a bend, small holes).
- `geometry.mass`: the folded volume is base + walls + bends (each bend a quarter ring: pi/4 x ((r + t)^2 - r^2) x its length);
  the flat pattern's volume is about the same.
- `model.tree_style`: 0 issues.

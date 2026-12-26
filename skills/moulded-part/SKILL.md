---
name: moulded-part
description: Model a cast, injection-moulded or 3D-printed part (housing, enclosure, cover, bracket): the outer shape, draft for the mould, a shell to one wall thickness, bosses and ribs, fillets on every edge. Use when the part is injection-moulded, cast or 3D printed: housings, enclosures, covers, anything with walls, draft, bosses or ribs. Not for a box folded from sheet (sheet-metal-part) or a block machined from solid (machined-part).
when: [moulded, molded, injection moulded, injection molded, cast, casting, die cast, 3d printed, printed part, enclosure, housing, draft, draft angle, screw boss, wall thickness, shell, shelled, open top box, injection moulding, injection molding, plastic case]
tools: [mt.describe_class, mt.find_class, sketch.solve, draft.insert, draft.verify, draft.measure, skill.read]
checks: [model.builds, geometry.mass.volume, model.tree_style, sketch.validity]
kinds: [part]
uses: [part-modelling, sketch-language]
---
# A moulded, cast or printed part: shape, draft, shell, bosses and ribs

These parts are made by filling a cavity, so the rules are about the cavity: one wall thickness everywhere (it cools evenly), draft on
every wall that slides out of the mould, bosses and ribs instead of thick solid, and rounded corners. Model in that order.

## The method

1. **Outer shape**: the plan outline (rounded corners in the sketch) extruded, or a revolve for a round part. The origin on the
   parting plane, where the mould splits.
2. **Draft**: `Geometry.Operations.DraftFaces` on the side walls (`selector = "vertical,curved"`), `neutral` = the parting plane,
   1 to 2 degrees for moulding, 2 to 3 for casting. A 3D-printed part needs none: skip this step.
3. **Shell**: `Geometry.Operations.ShellSolid` to the wall thickness (`open = "top"` or `"bottom"`, the face the mould core enters). A free, flowing outside:
   skill curved-product first.
4. **Bosses** for screws or heat-set inserts: `Geometry.Operations.Boss` with `at` = sketched points on the floor
   (`SketchPoints`), with its own draft and root fillet. Ribs between walls: `Geometry.Solids.Rib` along a sketched line.
5. **Fillets last**: inside and outside edges rounded (`FilletEdges`, skill solid-fillet-edges); the inside radius about half the wall.

## What not to do

- A solid block where a shell and ribs would do: thick sections sink and warp.
- Walls without draft on a moulded or cast part.
- A box minus a smaller box for the cavity: use ShellSolid, it keeps the wall even round the corners.

## Worked example

`examples/enclosure_base.mt`: an 80 x 50 x 20 enclosure base. One rounded-rectangle sketch extruded, 1.5 degree draft on the side
walls, shelled open at the top to 2 mm, four drafted screw bosses on the floor at sketched centres. Volume 16978.4 mm3 (measured; a
hand estimate from the features gives about 17060).

## Check before you finish

Run each with `draft_measure` (the same tool is `measure` in the Chat; either name works); a person can rerun any with `/check <id>`.

- `model.builds`: one body, no warnings. A shell that fails usually means a fillet or draft larger than the wall: shell first, or
  reduce the radius. The message names the place where the skin bends tighter than the wall.
- `geometry.mass`: the volume is the outer shape minus the cavity (outer minus walls and floor), plus the bosses and ribs; draft
  changes it by a percent or two.
- `model.tree_style`: 0 issues (a shell, not a box minus a box).
- 3D printed: `print.check` (`up`, `wall` in metres): support area, contact with the bed, walls under the minimum; it names a better
  side to put up. Moulded or cast: `geometry.wall` is the thinnest wall, and
  `surface.draft` (`pull` = the way the mould opens) the walls without draft and the undercuts.
- Look at it cut open (skill check-by-looking, `section_axis`): one wall thickness all round, bosses joined to the floor.

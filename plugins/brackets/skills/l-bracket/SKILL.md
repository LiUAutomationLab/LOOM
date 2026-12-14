---
name: l-bracket
description: Add an L-shaped angle bracket from the Brackets plugin and size it (leg, width, thickness) to fix one plate to another.
when: [bracket, angle bracket, l bracket, corner bracket, fix a panel, mounting bracket]
tools: [mt.describe_class, draft.insert, draft.set_input, draft.state, draft.measure]
checks: [model.builds, geometry.mass.volume]
---
# An L bracket from the Brackets plugin

`Plugins.Brackets.LBracket` makes the whole bracket in one module: a base plate along +X and an upright plate along +Z, both `width`
wide along +Y, joined along their shared edge. Its corner (`x`, `y`, `z`) is the outer corner of the base.

- Put the corner where the bracket should sit: on the face the base rests on, at the edge the upright stands on.
- `leg` is how far each plate reaches from the corner; `thickness` is the plate thickness (the same for both).
- The volume is 2 x leg x width x thickness - thickness x thickness x width. Check it with `draft_measure geometry.mass` after inserting.

## Worked example

`examples/one_bracket.mt`: the defaults (leg 60 mm, width 40 mm, thickness 5 mm): 2 x 60 x 40 x 5 - 5 x 5 x 40 = 23000 mm3.

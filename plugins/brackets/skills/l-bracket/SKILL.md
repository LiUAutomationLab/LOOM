---
name: l-bracket
description: Fix one plate to another with an L bracket from the Brackets plugin - put its corner on the joint, size its legs to the plates, and check it touches both. Use when a panel, shelf or plate must be held at a right angle to another. Not for welded corners (weldment) or a bracket that is the product itself (machined-part).
when: [l bracket, angle bracket, corner bracket, mounting bracket, bracket pair, fix a panel, right angle joint]
says: [bracket to hold, bracket to fix, brackets under the shelf]
unless: [weld the corner, welded bracket, brackets plugin, turn on, turn off]
tools: [mt.describe_class, draft.insert, draft.set_input, draft.state, draft.measure, draft.verify]
checks: [model.builds]
---
# Fixing a plate with an L bracket

`Plugins.Brackets.LBracket` is the whole bracket in one module: a base along +X, an upright along +Z, both `width` wide along +Y. Its
corner (`x`, `y`, `z`) is the outer corner of the base. A good bracket sits in the inside corner of the joint and touches both plates.

## Place it

1. Find the inside corner of the joint: the line where the upright plate meets the face of the base plate.
2. Put the bracket's corner on that line, on the face the base rests on. Read the plate faces with `draft_measure`; do not guess them.
3. If the upright plate faces the other way, the bracket must face the other way too: place it from the other side of the joint.

## Size it

1. `leg`: about half the height of the upright plate, and no longer than the base plate is deep.
2. `width`: narrower than the plate it holds, with room for its edges.
3. `thickness`: the same as the thinner plate is a safe start; ask when the load matters.
4. Two or more along a long joint: use the Bracket pair button, spaced so each holds an equal share.

## Mistakes to avoid

- The corner on the plate's centre instead of its face: the bracket ends up inside the plate.
- A leg longer than the plate: it sticks out past the edge.

## Worked example

`examples/one_bracket.mt`: one bracket with its defaults, standing at the origin.

## Check before you finish

- Does the model build, with the bracket as a body of its own?
- Does the bracket touch both plates and stand inside neither?
- Is each leg shorter than the plate it lies on?

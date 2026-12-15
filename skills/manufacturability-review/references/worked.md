# A review written out

Read with `skill_read manufacturability-review` and `reference=worked`. The part, the numbers and the findings below show the shape
of a review; copy the shape, not the findings.

## The job

A made-up case: a motor bracket, 200 off a year: a 2 mm mild steel sheet bent into an L (base 60 x 40 mm, wall 50 mm), welded
to a 6 mm machined plate that carries the motor, with four M5 screws and two dowel holes for the motor. Seven parts: bracket, plate, four screws, and a
spacer under the plate.

## What was run

`sheet.manufacturability` (2 warnings), `sheet.bends` (tightest bend 0.5 mm inside radius on 2 mm), `fasteners.fit` (0 failures),
`fabrication.cost` (material, laser, one bend and 120 mm of weld), `part.shape` (6 holes on the plate, 4 on the base).

## The findings

1. **High, bend radius**: the bend has a 0.5 mm inside radius on 2 mm steel (`sheet.bends`); the rule is at least the thickness. It
   cracks on the outside or needs a special tool. Change: radius 2 mm (one parameter, `bendRadius`).
2. **High, hole near the bend**: the 5.5 mm slot in the wall has its edge 2 mm from the bend (`sheet.manufacturability`); the rule is
   2.5 x 2 + 2 = 7 mm. It stretches oval when bent. Change: move it 5 mm up the wall, or lengthen the wall 5 mm.
3. **Medium, a part with no job (DFA)**: the spacer does not move, is the same steel and never comes apart: make it a 3 mm offset
   in the plate (one fewer part, one fewer weld).
4. **Medium, process**: the welded bracket and plate could be one 2 mm sheet part with the motor face bent up, if the motor's 0.05 mm
   face flatness can be held without machining. Ask the designer; it removes the weld and the machining (build it as a `/variant`
   and compare `fabrication.cost`).
5. **Low, standard holes**: the dowel holes are 4.1 mm drilled: make them 4 H7 reamed (hole wizard fit H7) so the dowels locate
   (tolerances-and-fits).

Passed: screws reach full engagement (`fasteners.fit`), flanges are longer than 4 x thickness, the flat pattern nests on stock sheet
(`nesting.yield`).

Next step offered: "I can build findings 1, 2 and 5 as a proposal, so you can compare cost and fit before you accept them."

## What a weak review would have said

"The bend looks tight and the part could be simpler; consider welding less." No feature, no number, no change: the designer cannot act
on it.

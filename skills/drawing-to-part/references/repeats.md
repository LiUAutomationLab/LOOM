# drawing-to-part: Repeats, pitch circles, TYP and units

## Reading repeats

- **Pitch (bolt) circle.** A dashed or chain circle that runs through the centres of several holes or bosses is construction: it
  places them, it is not an edge of the part. Its Ø is twice the distance from the part's centre to each hole centre. A Ø125 dashed
  circle with Ø16 TYP holes on it means holes at 62.5 mm from the centre, not Ø125 bosses.
- **TYP** (typical) after a size means every feature that looks the same has it: dimension one, pattern the rest. **nX** (`6X Ø9`,
  `36X R0.25`) gives the count. Equal spacing round a centre: a circular pattern of n; along a row: a linear pattern with the pitch
  between centres.
- **The sheet's HINT** names the feature it is about ("use a 5-sided polygon": the outline or the cut-out is a pentagon). Find where
  it fits before building anything else.
- **Symmetric** ("the part is symmetric"): put the origin on the symmetry, draw one side or one lobe, then mirror or pattern it.
- A shape built from one lobe, tooth or slot repeated round a centre is one sketch of that piece patterned, not each piece drawn.

## Building repeats in MT

- A feature on a body (a hole, a cut, a boss): make one, then `part_pattern` with kind circular (count, axis Z through the
  origin) or linear (count, spacing, direction), or `part_mirror` across a plane.
- In a sketch: draw one piece, then a `pattern` statement (linear: step and count; circular: centre and count) repeats it in the
  same outline. See sketch-language.
- Holes at points you draw: name the points in a sketch and use `sketch.points` (for example `HoleAtPoints at = grid.points`).

## Units

Sketch statements take units on every size: `point a 47.5mm 20mm`, `circle h a 8mm`. A bare number is metres: `point p 4 0` is
4 m away. A part that measures thousands of mm across, or whose volume is a million times off, has its sizes written without units.

## When the volume is off

- More than 20 % off: a feature is misread. Check, in this order: a dashed circle read as material, a diameter used as a radius,
  a TYP size applied once, a hidden pocket or step left out, the wrong view's depth.
- A few % off: a fillet, a chamfer or a small hole left out, or an inch size read as mm.
- Recompute the reading by hand before changing the model; ask only when two readings give the stated volume equally well.

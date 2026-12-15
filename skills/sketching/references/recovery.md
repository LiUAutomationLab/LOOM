# When a sketch will not solve, flips or stays loose

Read with `skill_read sketching` and `reference=recovery`. Call `sketch.solve` (a run) on the statements to see the solver's answer
before inserting them; in the model, `sketch.validity` names each sketch that is unsolved, open or under-defined.

## Over-defined or conflicting

The solver names the statement whose removal lets the rest be met ("remove or change dim dy o f #0"). Read it as a clue, not a verdict:

1. Find what that statement repeats. `vertical l1` and `symmetric a b H` both make a line vertical; a `dim` on a side the rectangle
   statement already sizes; `equal c1 c2` plus a diameter on both circles.
2. Remove the repeat. Keep the one that states the intent (the symmetry over the vertical; the parameter-driven dimension over the
   typed one).
3. Never add a relation or dimension to force a sketch to solve: two wrong statements do not make a right one.

## Will not solve, or solves the wrong way round

- Undo the last relation or dimension you added and solve again: most failures are the last statement.
- A dimension measured the wrong way (`dim dx a b` with b left of a) flips the shape: swap the points, or draw the points nearer to
  where they belong so the solver starts close.
- A point drawn on top of another, or a line of near-zero length, lets the solver turn the shape inside out: draw the rough shape at
  roughly the right size.
- A fillet "does not fit": the edge is shorter than the radius, or a unit is wrong (a bare `1` is one metre). Check the units first.
- An arc's ends at different distances from its centre: the centre is wrong, not the radius.

## Open profile

- `sketch.validity` reports `open_profiles`: a loop has a gap. Look for a line that ends at a point the next line does not start at,
  a line left out when the outline was edited, or two points that were meant to be one (`coincident P Q`, or use the same point name).
- A revolve section must be closed too: the edge on the axis is a real line, the `axis` is extra.

## Under-defined

- `free_degrees` > 0: some points still move. Find them (the sketch editor marks them; a model can solve with one more dimension and
  see which point moves).
- Tie each one to intent: a relation to a datum (coincident to O, symmetric about H or V, on a line), or a dimension from the datum the
  designer measures from, driven by a parameter. Not a `fix`, and not a typed number that only matches today's size.

## After a change breaks it (flex fails)

- `draft_flex` / `flex_check` names what changed (holes 2 -> 0, faces 8 -> 10). A hole or slot placed by a typed coordinate stays put
  while the edge moves: dimension it from the edge (`dim gap P r.s1 #i`) or from a centre line, driven by a parameter.
- A size that no parameter drives cannot follow: make it a parameter (`parameter.add`), bind the sketch's `dimensions` to it, flex again.

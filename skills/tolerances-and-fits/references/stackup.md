# Stack-ups

Read with `skill_read tolerances-and-fits` and `reference=stackup`.

## The steps

1. **Name the requirement**: the gap or overlap that must hold, with its limit (gap at least 0.02 mm, so the parts never jam).
2. **Draw the chain**: start at one face of the gap, step through each part that touches the next, and end at the other face. Each
   link is one size on one part; a part enters the chain once. A link that pushes the far face away adds (+), one that pulls it
   back subtracts (-).
3. **Table it**: link, part, nominal, sign, tolerance (+/-, or the limits of a fit).
4. **Worst case**: nominal gap = sum(+) - sum(-); largest gap = largest adds - smallest subtracts; smallest gap = smallest adds -
   largest subtracts. With symmetric tolerances the spread is the sum of all link tolerances.
5. **Judge and fix**: if the worst case breaks the requirement, in this order: tighten the cheapest link; dimension a part from its
   functional face so the chain loses a link; change a nominal to move the gap; as a last resort an adjustment (shim, slot), which a
   DFA review counts against the design.

## The example in the body, as a table

Requirement: the three parts fit in the housing with a gap of at least 0.

| Link | Part | Nominal (mm) | Sign | Tolerance (mm) |
|---|---|---|---|---|
| a | housing, inside width | 50.00 | + | +/-0.10 |
| b | spacer | 20.00 | - | +/-0.05 |
| c | gear hub | 19.80 | - | +/-0.05 |
| d | washer | 10.00 | - | +/-0.02 |

Nominal gap = 50.00 - (20.00 + 19.80 + 10.00) = 0.20. Spread = 0.10 + 0.05 + 0.05 + 0.02 = 0.22. Gap -0.02 to 0.42: it can jam.
With the housing at +/-0.05: spread 0.17, gap 0.03 to 0.37: it holds.

## Root-sum-square (statistical)

The `tolerance.stack` evaluator gives the statistical spread beside the worst case; do not work it out by hand. For the table above
it is 0.124, well under the worst case. It assumes many parts made in a centred, independent process; with few links or few parts it is optimistic.
Use it only when the designer accepts that a few assemblies in many thousands may not fit, and say which method you used.

## In MT

There is no stack-up check. Keep each link a named parameter so the chain can be read from the model, write the table in the reply,
and, if the designer wants it kept, offer to put it in the project's notes. `geometry.interference` on the nominal model only shows
the nominal gap (0.20 here), never the worst case.

# Dimensioning a sketch

Read with `skill_read sketching` and `reference=dimensioning`. A sketch is dimensioned right when every size the designer cares about is
one number, measured from where the designer measures it, and nothing else is a number. Then a change to one size moves only what it
should. A sketch of typed coordinates (`point t1 -69.81986mm 12mm`) builds once and breaks at the first change: never leave one.

## Which sizes

1. **Functional sizes first.** The ones that mate, fit, or are checked: hole positions and diameters, the overall envelope, a pitch, a
   wall. A size that only follows from others (an end gap, a total length) is worked from them, not dimensioned again.
2. **Read the sizes from the source, not the picture.** A written dimension, a view relation (tangent, aligned, equal) or an assumption
   you have said (part_sources). Never a size fitted to make the volume come out: the volume checks the result.

## What to measure from

3. **Datums.** The origin O and the axes H and V, put where the part's own datum is: a centre line when the part is symmetric, the
   edge or face it is located by otherwise (the drawing's datum letters). Draw the sketch so that datum lies on O.
4. **Baseline, not chain**, when position matters: every hole or feature from the same datum (`dim dx O h1`, `dim dx O h2` ...). A chain
   (each from the last) adds up its errors and moves everything after a change; use it only where the gaps themselves are the function.
5. **Symmetric about a centre line**: `symmetric a b V` (or H) and one size for both sides, never two numbers that must agree.

## Relations before numbers

6. Equal, concentric, tangent, horizontal, vertical, collinear, midpoint, symmetric say intent with no number. Three equal holes: one
   `dim diameter` and `equal c1 c2 c3`. A row: `horizontal h1 h2`. Exact forms: `mt_reference(topic="equal")`, never from memory.
7. One fact once. A relation and a dimension that both fix the same freedom over-define the sketch: remove one, never add more.

## Patterns and linked sizes (global variables)

8. **Pattern by pitch and count.** Dimension the first item from the datum and the pattern's spacing (`pattern row linear #p 0mm %0 ...`);
   never dimension the copies. When the count is a design variable, write it `%0` and bind the sketch's `counts = [inputs.count]`
   (an Integer parameter), as `#i` follows a length.
9. **Named parameters** for every driving size (`#i` reads `dimensions[i]`), named as the designer says them (pitch, toothHeight,
   holeSpacing), with a domain. A size that follows from others is an expression in `dimensions`
   (`2 * inputs.margin + (inputs.count - 1) * inputs.pitch + inputs.toothWidth`), so changing one variable keeps the rest consistent.
10. **Reference sizes** show a size without driving it: `ref dx h1 h3` (a `dim` without its value). Use one for a size a reader wants
    to see that the others already fix.

## Examples

`examples/`: row_datum_holes (baseline from the datum edges, equal holes, a level row, a reference span; fully defined by seven
parameters) and tooth_pattern_linked (first tooth from the datum, a sketch pattern by pitch, the strip length worked from the variables).
A sketch whose dimensions are expressions shows as unchecked in `sketch.validity`: flex it.

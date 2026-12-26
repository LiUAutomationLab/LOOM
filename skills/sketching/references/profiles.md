# The profile each feature needs

Read with `skill_read sketching` and `reference=profiles`. The class and its inputs: `mt.describe_class` (a run) or `find_class` (the
Chat). The statement syntax: sketch-language.

## Extrude, extrude cut, boss, pocket

- One or more **closed loops** of lines and arcs (or a shape tool). A loop inside another is a hole; a loop inside that hole is material
  again. Loops that touch or cross become one region: keep a hole clear of the outline it sits in, or the result changes shape.
- A curved side is an arc with its radius as a size, or arcs tangent to each other; a spline only for a free shape that arcs cannot describe.
  Never a row of short lines: a list of points is for real flat sides and corners.
- Separate loops side by side make separate bodies from one extrude: wanted for a layout (two parts), a mistake for one part.
- Sketch on the plane the feature starts from: the datum for a base feature, an `OffsetPlane` at the face for a pocket or boss. A cut
  sketched on a top face cuts down: its distance is negative (or `ExtrudeCutThroughAll`).
- Draw the outline the feature shows in that view, not the solid's silhouette from another side.

## Revolve

- **Half the section**, on one side of the axis, as one closed loop. A bore is the loop's inner edge kept off the axis; a solid part has
  an edge ON the axis line. The loop must never cross the axis: the solid would fold through itself.
- The axis is a centre line in the sketch (`axis NAME P Q`) through two points that are held on it (horizontal or vertical, coincident
  with O), so it stays put when sizes change.
- Diameters are what the designer gives: dimension the radius as `#i*0.5` of the diameter parameter, so the parameter reads as a
  diameter.
- A shoulder is two lines (one along the axis, one square to it), never one slanted line; a chamfer is its own short line.

## Sweep

- The path and the section are separate sketches (or a curve for the path). The section sits on a plane square to the path at its start.
- The path's tightest bend radius must be larger than the section's half-size, or the sweep folds.
- Prefer a rounded polyline or tangent lines and arcs for the path; a spline only where the shape needs it.

## Loft

- One closed section per plane, in order along the loft (`LoftSketches` takes the profiles in that order).
- Every section has the **same number of entities** and the same start corner (draw each with the same shape tool and the same corner
  first). A square to a circle twists unless the circle is split into four arcs to match.
- The planes are datums (`OffsetPlane` at the stations), not faces of a body.

## Rib, thin feature, sheet-metal base

- An **open** profile: the rib's centre line, the sheet's mid-line or inside line. The thickness is the feature's input, not two lines.
- A sheet-metal profile leaves room for the bend radius at every corner (sheet-metal-part has the numbers).

## Layout (skeleton) sketch

- Holds what several parts share: a footprint, a bolt pattern, a pitch, a centre distance. Each part reads it (its `profile`, its points
  through `SketchPoints`, or its dimensions list) and is placed from it (`startOffset`, an `OffsetPlane`), never dimensioned from another
  part. Change the layout once and every part follows, still lined up.
- In an assembly the layout lives in the assembly (top-down): skill assembly-structure.

## Points for features

- A sketch of points alone (hole centres) is allowed: `SketchPoints` lists them for `IsoHoleSeries`. Tie each point to the datums by
  relations and dimensions, as any other sketch.

---
name: sketch-language
description: Reference for writing sketches, planes, extrudes and cuts in MT: entities, rules, dimensions, shorthands and which way an extrude goes. Use as the syntax reference while writing any sketch, plane, extrude or cut in MT.
when: [sketch syntax, sketch entities, sketch statements, sketch language]
tools: [mt.grammar, mt.describe_class, sketch.solve, draft.insert, draft.state, draft.measure]
checks: [model.builds, sketch.validity]
---
# Sketch language: how to write sketches, planes, extrudes and cuts in MT

This is the reference: how to *write* a sketch and the features that read it. *Which* features to build, and in what order, is the
part-modelling skill; read that first. The statement list is the one the sketch parser (`mtstudio/kernel/sketch.py`) accepts.

## Sketch module syntax: plane, entities and dimensions

A sketch is one module of class `Geometry.Sketches.Sketch` with three inputs: `plane` (a Plane, usually from a `Geometry.Planes.StandardPlane`
module), `entities` (a list of strings, one statement each) and `dimensions` (a list of lengths that `#i` in a statement refers to).
Its outputs are `profile` (the closed outline, for extrudes and cuts), `plane` (the plane it sits on) and `axis` (a centre line, for revolves).

`entities` and `dimensions` are MT lists: square brackets, entries separated by commas, each entity a double-quoted string
(`["point a 0 0", "line l1 a b"]`, not a JSON object or bare words), each dimension a length with its unit (`[80 mm, 10 mm]`).
A plane's `orientation` is a quoted string too: `front.orientation = "XZ";`.

    module Geometry.Planes.StandardPlane front;
    front.orientation = "XZ";
    module Geometry.Sketches.Sketch outline;
    outline.plane = front.plane;
    outline.entities = [
      "point a 0 0",
      "point b 0.08 0",
      "point c 0.08 0.01",
      "point d 0 0.01",
      "line l1 a b",
      "line l2 b c",
      "line l3 c d",
      "line l4 d a",
      "horizontal l1",
      "vertical l2",
      "coincident O a",
      "dim dx a b #0",
      "dim dy b c #1"
    ];
    outline.dimensions = [
      80 mm,
      10 mm
    ];

## Sketch entities and statements: point, line, arc, circle, rules, dim

Coordinates and radii in the statements are in **metres** (0.08 is 80 mm); `u` runs along the sketch's first axis and `v` along its second.
`O` is the sketch origin and always exists.

- `point NAME U V` a point (add `fixed` to pin it)
- `line NAME P Q` a straight edge between two points
- `arc NAME C P Q` (or `arc NAME C P Q cw`) an arc: **C is the centre**, P and Q are its **two end points**. P and Q must be different
  points, both at the same distance (the radius) from C; the arc runs counter-clockwise from P to Q (seen with u to the right and v up),
  or clockwise with `cw`. The centre is a point of its own and is not one of the ends: `arc top a b a` is wrong (its ends are the
  same point, so it has no length). A half circle round the right end of a 60 x 40 outline: `point m 0.06 0.02`, ends
  `point b 0.06 0` and `point c 0.06 0.04`, then `arc r m b c` (counter-clockwise from b, round through x = 0.08, to c).
- `circle NAME C R` a full circle of radius R about C (a circle inside the outline is a hole)
- `spline NAME P1 P2 ... Pn` a smooth curve through the points
- `axis NAME P Q` a construction centre line (not part of the outline)
- rules: `horizontal L`, `vertical L`, `horizontal P Q`, `vertical P Q`, `coincident P Q`, `parallel L M`, `perpendicular L M`,
  `equal E F`, `midpoint P L` (L a line), `symmetric P Q L`, `online P E`, `fix P`, `tangent E F` (see below)
- dimensions: `dim dx P Q V`, `dim dy P Q V`, `dim distance P Q V`, `dim radius E V`, `dim angle L M D` (degrees), `dim angle L D`.
  V is metres or `#i`, the i-th entry of the dimensions list (which carries units: `30 mm`).

A sketch holds one or more closed outlines of lines and arcs; a circle or outline inside another makes a hole (an island inside a hole
is material again). Rules and dimensions are optional for the shape: the stored coordinates already place every point, and the solver
only moves points to satisfy the rules you give. So you can draw an outline by writing its corner points and the lines between them.

## Shorthands, tangents, fillets and units: rectangle, slot, polygon, ellipse, tangent, fillet

These save most of the work; each part they make has a name the rest of the sketch can use (full reference: the sketch language guide).

- Point statements take numbers only, never `#i`: give a point a rough position and fix it with dims (`dim dx O a #0`). A sketch of
  points alone (hole centres) is allowed; `Geometry.Sketches.SketchPoints` lists them for IsoHoleSeries.
- Units on numbers: `point a 47.5mm 20mm`, `circle h c 6mm`, `0.5in`; bare numbers are metres. `dim diameter E V` dimensions a circle by Ø.
- `rectangle R P W H` (corner P, W along u, H along v), `rectangle R centre C W H` (centred on C), `rectangle R P Q` (opposite corners):
  corners `R.p1`..`R.p4`, sides `R.s1`..`R.s4`. Example: `rectangle base O 80mm 40mm`.
- `slot S C1 C2 W`: a straight slot W wide with round ends centred on points C1 and C2.
- `polygon P C N R [inscribed|circumscribed|flats]`: a regular polygon (a hexagon 13 mm across flats: `polygon nut O 6 13mm flats`).
- `ellipse NAME C A B [D]`: an ellipse about C with half-axes A and B, turned D degrees.
- `tangent E F`: a line and an arc/circle, or two arcs/circles, touch: draw roughly, add the rule, and the solver finds the tangent points.
- `fillet NAME E F R` or `fillet NAME P R`: round a corner with radius R; the edges are trimmed for you, and `NAME.c`, `NAME.t1`,
  `NAME.t2` can be dimensioned to. Example: `fillet f1 base.p3 10mm`.
- `midpoint P A B` (between two points), `construction E` (E guides the solver but is not part of the outline), built-in axes `H` and `V`
  through O, `dim corner L M D` (the angle inside the corner of lines L and M).
- Outlines that touch become one face; separate outlines in one sketch make separate regions (an extrude makes one body per region).

## Planes and directions: XY, XZ, YZ and which way an extrude goes

`Geometry.Planes.StandardPlane` with `orientation` "XY", "XZ" or "YZ":

| plane | sketch u | sketch v | normal (positive extrude) |
|---|---|---|---|
| XY (top) | +X | +Y | +Z (up) |
| XZ (front) | +X | +Z | -Y (toward the viewer) |
| YZ (right) | +Y | +Z | +X |

So a front-view outline is drawn on XZ with u = x (width) and v = z (height), and a positive extrude distance goes toward -Y; a negative
distance goes the other way. `Geometry.Planes.OffsetPlane` moves a plane along its normal by a distance (on XZ, `distance = 20 mm` is at
y = -20 mm). `Geometry.Solids.ExtrudeSymmetric` extrudes half the distance each way.

## Extrude a sketch into a solid, cut, union

- `Geometry.Solids.ExtrudeClosedProfile`: `profile = sketch.profile`, `plane = sketch.plane`, `distance = 28 mm` makes a solid (arcs and
  holes in the outline are fine).
- `Geometry.Solids.ExtrudeSymmetric`: the same, both ways from the plane.
- `Geometry.Operations.ExtrudeCut`: `solid = body.solid`, `profile`, `plane`, `distance` cuts the outline into a solid to that depth. The
  distance runs along the plane's normal like an extrude: a pocket sketched on the top face of a plate (an XY plane offset up to it) cuts
  down, so its distance is negative (`-4 mm`). `direction = "both ways"` cuts that far each way.
- `Geometry.Operations.ExtrudeCutThroughAll`: `solid`, `profile`, `plane` cuts through everything (holes through a part).
- `Geometry.Boolean.BooleanUnion`: `target = a.solid`, `tool = b.solid`, optional `tools = [c.solid, d.solid]` joins solids.
- `Geometry.Boolean.BooleanDifference`: `target`, `tool` removes one solid from another.

A new body (an extrude, a box) is shown and measured as a model output when it is inserted; a cut or union takes the place of the
output it works on, so at the end the model shows one finished solid.


## Worked examples: rounded plate, slotted plate, pocketed plate

- `examples/rounded_plate.mt`: a 10 mm plate, 60 x 40 mm with its right end rounded R20 and a 12 mm hole at the centre of the round,
  drawn as line, arc, line, line plus a circle: `arc r m b c` with centre m (0.06, 0.02) and ends b (0.06, 0) and c (0.06, 0.04).
- `examples/slotted_plate.mt`: a plate with rounded corners, a slot and a hexagon hole, all from the rectangle, fillet, slot and polygon
  shorthands in one sketch.
- `examples/pocketed_plate.mt`: a 100 x 50 x 8 mm plate drawn with rules and dimensions, and a 60 x 30 mm pocket 4 mm deep cut with
  ExtrudeCut from a sketch on the plate's top face (an OffsetPlane, so the cut distance is negative).

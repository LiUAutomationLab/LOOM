---
name: sketch-language
description: Reference for writing sketches, planes, extrudes and cuts in MT: entities, rules, dimensions, shorthands and which way an extrude goes. Use as the syntax reference while writing any sketch, plane, extrude or cut in MT.
when: [sketch syntax, sketch entities, sketch statements, sketch language, sketch code, syntax sketch, syntax extrude]
says: [syntax for, what is the syntax, which way does an extrude]
tools: [mt.grammar, mt.describe_class, sketch.solve, draft.insert, draft.state, draft.measure]
checks: [model.builds, sketch.validity]
user-invocable: false
---
# Sketch language: how to write sketches, planes, extrudes and cuts in MT

This is the reference: how to *write* a sketch and the features that read it. *Which* features to build, and in what order, is the
part-modelling skill; read that first. This page teaches the statements most parts need; it is not the whole language. **Every statement
the parser accepts**, with its exact forms and a line written in each, comes from `mt_reference`: with no topic it lists them one line each,
and `mt_reference(topic="chamfer")` gives that statement's forms. Look a statement up there before guessing it (chamfer, concentric,
collinear, text, bspline, conic, offset, pattern ...).

## Sketch module syntax: plane, entities and sizes

A sketch is one module of class `Geometry.Sketches.Sketch` with three inputs: `plane` (a Plane, usually from a `Geometry.Planes.StandardPlane`
module), `entities` (a list of strings, one statement each) and `sizes` (the named sizes the statements use: `width = 80 mm`).
Its outputs are `profile` (the closed outline, for extrudes and cuts), `plane` (the plane it sits on) and `axis` (a centre line, for revolves).

`entities` and `dimensions` are MT lists: square brackets, entries separated by commas, each entity a double-quoted string
(`["point a 0 0", "line l1 a b"]`, not a JSON object or bare words), each size a name and a value with its unit (`[length = 80 mm, thick = 10 mm]`).
With the part tools an outline of straight sides is quicker as a list of corners: `part_sketch(corners=["0, 0", "length, 0", "length, height round 3 mm", "0, height"])`;
`turn="v"` adds the centre line to turn it about. It writes the points, lines and sizes for you.
A name is one word, not a word of the sketch language or the name of a shape; a later size may use an earlier one (`half = length / 2`).
Older sketches have a `dimensions` list instead, read by number (`#0`, `#1`): keep that form when you edit one.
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
      "dim dx a b length",
      "dim dy b c thick"
    ];
    outline.sizes = [
      length = 80 mm,
      thick = 10 mm
    ];

## Sketch entities and statements: point, line, arc, circle, rules, dim

Write every coordinate and radius with its unit (`80mm`): a bare number is **metres** (0.08 is 80 mm, and 4 is 4 m); `u` runs along the sketch's first axis and `v` along its second.
`O` is the sketch origin and always exists.

- `point NAME U V` a point (add `fixed` to pin it)
- `line NAME P Q` a straight edge between two points
- `arc NAME C P Q` (or `arc NAME C P Q cw`) an arc: **C is the centre**, P and Q are its **two end points**. P and Q must be different
  points, both at the same distance (the radius) from C; the arc runs counter-clockwise from P to Q (seen with u to the right and v up),
  or clockwise with `cw`. The centre is a point of its own and is not one of the ends: `arc top a b a` is wrong (its ends are the
  same point, so it has no length). A half circle round the right end of a 60 x 40 outline: `point m 0.06 0.02`, ends
  `point b 0.06 0` and `point c 0.06 0.04`, then `arc r m b c` (counter-clockwise from b, round through x = 0.08, to c).
- `circle NAME C R` a full circle of radius R about C (a circle inside the outline is a hole)
- `spline NAME P1 P2 ... Pn` a smooth curve through the points (P1 last closes it)
- `axis NAME P Q` a construction centre line (not part of the outline)
- rules: `horizontal L`, `vertical L`, `horizontal P Q`, `vertical P Q`, `coincident P Q`, `parallel L M`, `perpendicular L M`,
  `equal E F`, `midpoint P L` (L a line), `symmetric P Q L`, `online P E`, `fix P`, `tangent E F` (see below)
- dimensions: `dim dx P Q V`, `dim dy P Q V`, `dim distance P Q V`, `dim radius E V`, `dim angle L M D` (degrees), `dim angle L D`.
  V is a length with its unit, the name of a size, or `#i`, the i-th entry of the dimensions list.

A sketch holds one or more closed outlines of lines and arcs; a circle or outline inside another makes a hole (an island inside a hole
is material again). Rules and dimensions are optional for the shape: the stored coordinates already place every point, and the solver
only moves points to satisfy the rules you give. So you can draw an outline by writing its corner points and the lines between them.

## Shorthands, tangents, fillets and units: rectangle, slot, polygon, ellipse, tangent, fillet

These save most of the work; each part they make has a name the rest of the sketch can use (full reference: the sketch language guide).

- Point statements take numbers only, never a size: give a point a rough position and fix it with dims (`dim dx O a across`). A sketch of
  points alone (hole centres) is allowed; the sketch's `points` output lists them (`HoleAtPoints at = grid.points`, PatternAtPoints).
- Units on numbers: `point a 47.5mm 20mm`, `circle h c 6mm`, `0.5in`; bare numbers are metres (part_sketch refuses a bare 1 or more). A drawing's Ø:
  `circle h c dia 12mm`. A line by its ends: `line l1 0 0 40mm 0` (an end on a point already drawn joins it).
- `rectangle R P W H` (corner P, W along u, H along v), `rectangle R centre C W H` (centred on C), `rectangle R P Q` (opposite corners):
  corners `R.p1`..`R.p4`, sides `R.s1`..`R.s4`. Example: `rectangle base O 80mm 40mm`.
- `slot S C1 C2 W`: a straight slot W wide with round ends centred on points C1 and C2.
- `polygon P C N R [inscribed|circumscribed|flats]`: a regular polygon (a hexagon 13 mm across flats: `polygon nut O 6 13mm flats`).
- `pattern NAME linear DU DV N ITEM...`, `pattern NAME circular C N [ANGLE] ITEM...`: N in all of items drawn before it (a shape by its
  name), copies `NAME.1.ITEM` ...: 24 teeth `pattern teeth linear 6.833mm 0 24 tooth`, 6 holes `pattern ring circular O 6 hole`.
- `ellipse NAME C A B [D]`: an ellipse about C with half-axes A and B, turned D degrees. `earc NAME C A B D P Q` is the part of it from point P counter-clockwise to point Q.
- `text T P H "words {width}" [path E]`: letters H tall at P, or along edge E; `{width}` shows that size. `font "Single line"` gives open strokes to engrave.
- `offset S W*0.5 l1 l2 symmetric caparc` with `construction l1 l2`: a slot W wide along lines, arcs or one spline.
- `tangent E F`: a line and an arc/circle, or two arcs/circles, touch: draw roughly, add the rule, and the solver finds the tangent points.
- `fillet NAME E F R` or `fillet NAME P R`: round a corner with radius R; the edges are trimmed for you, and `NAME.c`, `NAME.t1`,
  `NAME.t2` can be dimensioned to. Example: `fillet f1 base.p3 10mm`.
- `midpoint P A B` (between two points), `construction E` (E guides the solver but is not part of the outline), built-in axes `H` and `V`
  through O, `dim corner L M D` (the angle inside the corner of lines L and M).
- A group of shapes used more than once: `block NAME = STATEMENT; STATEMENT ...` (O is its base point), then one line a copy,
  `insert k1 NAME 20mm 10mm turn 90 fixed`. Change the block and every copy follows; `k1.ITEM` names a copy's shape.
- Outlines that touch become one face; separate outlines in one sketch make separate regions (an extrude makes one body per region).

## Curved outlines: arcs first, then one spline, never short lines

Take the first that can describe the shape:

1. One constant radius: `arc` or `circle`, with `dim radius NAME size`, the size a parameter.
2. A smooth outline of a few radii (a pad, a handle, a dome): `arc`s and `line`s, `tangent` at each joint, a `dim radius` on each arc.
   Go on until nothing is free, or a changed radius moves the rest. Example: `examples/curved_pad.mt`.
   No sums for the meeting points: place the points **roughly** and let the rules and sizes move them, as in any CAD sketcher. For end radii r1, r2 and side
   radius R: the end centres on the axis, `length - r1 - r2` apart; the points where the arcs meet straight above and below an end centre, at its radius;
   each side's centre between the ends, across the axis from its arc, about `R - r1` away. Arcs run counter-clockwise: the right end from its lower point to its upper one, the top side from
   right to left. Then the four `tangent`s and the sizes; the whole length is a size too, and the box after the extrude must show it.
3. An oval with two axes: `ellipse`.
4. A free shape that arcs cannot describe (a saddle, a grip): one closed `spline rim a b c d a` through few points, 8 to 16. It has no radius
   to dimension.
5. A list of points (`ClosedPolygonProfile`, or many `line`s): only for real flat sides and corners. Short lines along a curve leave facets
   that show, gaps in a fillet, and no radius on the drawing.

## 3D sketch: a path through space with sizes, relations and rounded corners

`Geometry.Sketches.Sketch3D` joins points in space into one `path` for a pipe, a sweep or a cable. The words are those of the 2D sketch.

    module Geometry.Sketches.Sketch3D route;
    route.entities = [
      "point a 0mm 0mm 0mm",
      "point b 90mm 0mm 0mm",
      "point c 90mm 0mm 50mm",
      "line l1 a b",
      "line l2 b c",
      "parallel l1 X",
      "parallel l2 Z",
      "dim distance a b #0",
      "dim distance b c #1",
      "fillet bend all 12mm"
    ];
    route.dimensions = [inputs.reach, 50 mm];

- Edges: `line NAME P Q`, `arc NAME P M Q` (from P **through** M to Q, not by its centre), `spline NAME P1 ... Pn`. They join end to end.
- `X`, `Y`, `Z` are the axes, `XY`, `XZ`, `YZ` the planes and `O` the origin. A coordinate may be a size here: `point b #0 0mm 0mm`.
- Relations: `fix`, `coincident`, `online`, `parallel`, `perpendicular`, `equal`, `midpoint`, `tangent`,
  `collinear L M`, `symmetric A B PLANE`. Sizes: `dim distance`, `dx`, `dy`, `dz`,
  `gap P PLANE` (a distance to a plane, face or line), `radius ARC`, `angle`, `corner L M`, `anglepts`. Angles go in `angles` and are read as `@0`.
- Length of pipe or cable: `dim pathlength l1 l2 #0` (rounded corners counted as rounded). To read a size without holding it: `ref distance a b`;
  with `name:gap` at its end a later step reads it as `route.sizes.gap`.
- Round the corners with `fillet NAME all R`, or one with `fillet NAME P R`; do not draw the bends as arcs.
- A point on a part: `corner NAME I J`, or `edge` / `face NAME I J` with `online P NAME`: I counts in `references` (`[base.solid]`), J in `picks`
  (`[Pick(100 mm, 0 mm, 20 mm)]`, or a face by name, `Face("base.top")`). The route then follows the part. `mt_reference(topic="corner")` has the forms.
- A joint origin of the part, by its name: `picks = [Face("mount")]`, then `corner c 0 0` is its point and `edge up 0 0` its axis (`parallel l1 up`).
- `tangent l1 NAME` with a curved face of the part: the line touches it.
- A work plane, axis or point of the model: `plane NAME I` (`planes`), `datum NAME I` (`axes`), `spot NAME I` (`marks`). `spot` is a point to draw to.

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
- `examples/curved_pad.mt`: a soft pad of four tangent arcs, each radius a parameter, its top rim rounded by one FilletEdges.
- `examples/block_plate.mt`: a plate with the same keyhole twice, the second one turned: one `block`, two `insert` lines.
- `examples/pocketed_plate.mt`: a 100 x 50 x 8 mm plate drawn with rules and dimensions, and a 60 x 30 mm pocket 4 mm deep cut with
  ExtrudeCut from a sketch on the plate's top face (an OffsetPlane, so the cut distance is negative).

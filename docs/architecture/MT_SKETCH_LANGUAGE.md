# MT sketch language

A sketch is one `Geometry.Sketches.Sketch` module: a plane, an ordered list of short text statements (`entities`) and the lists of values
the statements refer to (`dimensions`, written `#0`, `#1` ...; `angles`, written `@0`, `@1` ...). The statements are solved and turned into a
profile by `mtstudio/kernel/sketch.py`; the sketch editor (`ui/src/sketch/sketchModel.js`) reads and writes the same statements.

```
module Geometry.Sketches.Sketch plate;
plate.plane = top.plane;
plate.entities = ["rectangle r centre O #0 #1", "fillet f1 r.p1 #2", "fillet f2 r.p3 #2", "point h 0 0", "circle bore h 5mm", "dim diameter bore #3"];
plate.dimensions = [80 mm, 50 mm, 6 mm, 12 mm];
```

## Sketch coordinates and units

`u` runs along the plane's first axis and `v` along its second (on the Front plane, u is X and v is Z; on Top, X and Y; on Right, Y and Z).
`O` is the sketch origin; it always exists and never moves. A bare number in a statement is metres (`point a 0.0475 0.02`). A length may
instead carry a unit written straight after the number, with no space: `mm`, `cm`, `m`, `in`, `ft` (`point a 47.5mm 20mm`,
`circle c a 0.25in`, `dim dx a b 1.5in`). Both forms can be mixed in one sketch. Write lengths with a unit: the editor and the
importers write millimetres with the unit (`point a 47.5mm 20mm`), so a sketch reads in the unit the editor shows. A bare number is
still read as metres so older sketches open unchanged; editing one writes it back in millimetres (the same geometry).

Angles are degrees as a plain number (`30`), or with `deg` or `rad` (`30deg`, `0.5236rad`), or `@i` (an entry of the angles list, which
may follow a model parameter). A value `V` in a dimension is a length, or `#i` (an entry of the dimensions list); `#i*k` scales an entry
(`#0*0.5` is half of it).

## Points and edges

```
point NAME U V [fixed]     a point; `fixed` keeps it where it is
line NAME P Q              straight edge from P to Q
arc NAME C P Q [cw]        arc about centre C from P to Q
circle NAME C R            full circle, radius R, about C
ellipse NAME C A B [D]     full ellipse about C: half-axis A along the direction D (degrees from the first axis, default 0), B across it
spline NAME P1 ... Pn      smooth curve through the points; repeat P1 at the end for a closed curve
  [handle P D [pull W]]    the curve leaves fit point P at D degrees; pull W: how hard (1 plain, above 1 fuller, below 1 tighter)
axis NAME P Q              centre line, construction only; the first one is the sketch's `axis` output (Revolve)
construction E [F ...]     the edges help the solver but are not part of the profile; the editor draws them dashed
```

The built-in names `H` and `V` are construction lines through `O` along the first and the second axis (unless the sketch names its own
point or edge `H` or `V`). Use them wherever a line is wanted: `symmetric a b V`, `online c H`, `tangent H k`, `dim angle H l1 30`.

## Arc direction

`arc NAME C P Q` runs counter-clockwise from P to Q as the sketch is seen with u to the right and v up (looking against the plane normal);
`arc NAME C P Q cw` runs clockwise. So `arc k O a b` with a = (r, 0) and b = (-r, 0) is the upper half circle, and the same with `cw` the
lower half. The two ends are always held the same distance from the centre. An arc that is `tangent` to an edge it shares an end with
turns whichever way makes that joint smooth, so `cw` does not have to be worked out for tangent arcs; the arcs a `fillet` adds and the
arcs of a `slot` are always made the right way round.

In the editor, the Ellipse tool (J) draws one with three clicks: the centre, the end of the long half-axis (its length and turn), then a
point that sets the width across it. It is drawn, picked and selected like a circle; the properties panel edits its half-axes and turn.

## Rules

```
horizontal L | horizontal P Q      a line (or two points) level with the first axis
vertical L | vertical P Q          the same along the second axis
coincident P Q             P and Q are one point (the first name stands for both)
parallel L M               two lines run the same way
perpendicular L M          two lines meet at a right angle
tangent E F                a line and a circle/arc, or two circles/arcs, touch without crossing
equal E F [G ...]          lines of one length, or circles/arcs of one radius (each equal to E)
midpoint P L               P halfway along line L
midpoint P A B             P halfway between points A and B
midpoint P K               P halfway round arc K (on the arc, as far from one end as from the other)
symmetric P Q L            P and Q are mirror images in line L (H and V work)
online P E                 P on the infinite line through line E, or on the circle of circle/arc E
fix P                      P does not move
```

`tangent` keeps the side the shapes were drawn on: a line keeps the centre on the side it is drawn, two circles touch outside each other
or one inside the other, whichever is nearer to the drawing. When the two share an end point (a line running into an arc) they touch at
that point. Tangent points therefore never need to be worked out by hand: draw the shape roughly and add the tangent rules. In the editor
the Tangent tool (G) takes two clicks, a line or circle/arc and then the other, or works on two edges selected first.

## Dimensions

```
dim dx P Q V               Q.u - P.u = V (signed)
dim dy P Q V               Q.v - P.v = V (signed)
dim distance P Q V         the distance from P to Q
dim distance P Q V condition min K [max L]   to the near (min) or far (max) side of circle/arc K centred on P or Q (a ligament)
dim radius E V             radius of circle or arc E
dim diameter E V           diameter of circle or arc E (drawings give the diameter of a hole)
dim angle L M D            the angle from line L to line M, counter-clockwise, is D
dim angle L D              the angle from the first axis to line L, counter-clockwise, is D
dim corner L M D           L and M meet at a point: the angle between them inside the corner, 0 < D < 180
dim anglepts P V Q D       the angle at point V from the ray to P round to the ray to Q, counter-clockwise, 0 < D < 360 (above 180 is the reflex side;
                           naming P and Q the other way round measures the other way)
dim gap P L V              the distance from point P to the (infinite) line through L, square to it
dim between L M V          the distance from the middle of line M to the line through L, square to it: the gap of two parallel lines
dim arclength E V          the length along arc E
dim arcangle E D           the angle arc E sweeps, 0 < D < 360
dim pathlength E F ... V   the lengths along lines, arcs and circles E, F ... add up to V: a path (audit SK-057)
dim doubleangle L C D      line L and its mirror image in centre line C are D apart: twice the angle from C to L (a cone's included angle)
dim major E V              the long half-axis of ellipse E
dim minor E V              the short half-axis of ellipse E
ref KIND ...               a driven (reference) dimension: the same statements without the value (ref distance P Q, ref radius E, ref angle L M, ref corner L M,
                           ref anglepts P V Q, ref gap P L, ref between L M, ref arclength E, ref arcangle E, ref dx P Q ...). It measures and holds nothing;
                           the readings come back from the solver, in the order the ref statements are written, as `measured`
... at DU DV               after a dx, dy, distance, gap, between, radius or diameter dim (or ref): where the editor draws its value, DU and DV from
                           the middle of what it measures (the two points' midpoint, the circle's or arc's centre; for gap and between the middle
                           between the point, or the second line's middle, and its foot on the line). Not geometry: the solver leaves it out
... at DU DV ordinate      a dx or dy drawn as an ordinate: a leader from Q to the value, which reads as Q's coordinate from P (the Ordinate
                           method of the Dimension tool writes one per point, all from the same zero P, with the sign kept)
```

`at` is what the Dimension tool writes when the value is placed with a click (as in SolidWorks: pick, move the value where it should
stand, click, type), and when a value is dragged: `dim dy O p5 #1 at -8mm 0mm` stands to the left of its points, `dim dx O p1 #0 at 0mm
-6mm` below them. Without it the editor puts the value in its usual place (a horizontal one above, a vertical one to the right).

The sign rule of `dim angle`: turn line L counter-clockwise by D degrees and it lies along line M (or along L, from the first axis). A line
has no direction, so D and D + 180 are the same rule and the order of a line's two points does not matter; but the order of L and M does:
`dim angle L M 65` is the same as `dim angle M L -65`, which is the same as `dim angle M L 115`. A line 50 degrees up to the right is
`dim angle l 50`; one 50 degrees up to the left is `dim angle l 130` (or `-50`). The editor's Angle box shows and writes this same signed
angle. When a drawing gives the angle between two edges at a corner, `dim corner` is the plain choice: `dim corner l1 l2 65` is the 65
degrees inside the corner whichever line is named first and whichever way the lines were drawn.

## Shorthands

A shorthand stands for a group of plain statements and gives every part a name that the rest of the sketch can use.

```
rectangle R P Q            corners at points P and Q
rectangle R P W H          corner at point P, W along u, H along v (values: 40mm, #0 ...)
rectangle R centre C Q     centred on point C, one corner at point Q
rectangle R centre C W H   centred on point C, W by H
rectangle R centre U V W H centred at U, V (lengths), W by H
```
Corners `R.p1` (the first corner, P), `R.p2`, `R.p3` (the opposite corner, Q) and `R.p4`; sides `R.s1` (p1 to p2, horizontal), `R.s2`
(vertical), `R.s3`, `R.s4`. Counter-clockwise when W and H are positive.

```
slot S C1 C2 W             straight slot, W wide, round ends centred on points C1 and C2
```
Lines `S.l1`, `S.l2`, end arcs `S.k1` (about C1) and `S.k2` (about C2), their ends `S.a1`, `S.b1`, `S.a2`, `S.b2`.

```
polygon P C N R [inscribed|circumscribed|flats] [D|free]
```
A regular N-sided polygon about point C. `inscribed` (the default): R is the distance to the corners; `circumscribed`: R is the distance to
the middle of the sides; `flats`: R is the width across flats (a hexagon nut: `polygon nut O 6 13mm flats`). The first corner `P.p1`
sits at D degrees from the first axis (default 0, so a hexagon has its flats level); `free` leaves the turn to other rules. Corners
`P.p1`..`P.pN`, sides `P.s1`..`P.sN`, construction circle `P.c` through the corners.

## Fillets

```
fillet NAME E F R          round the corner where line/arc E meets line/arc F with an arc of radius R
fillet NAME P R            round the corner at point P (exactly two lines or arcs end there)
```
The fillet is solved with the rest of the sketch: the arc `NAME` about `NAME.c` touches the first edge at `NAME.t1` and the second at
`NAME.t2`, the edges are cut back to those points and the arc turns the way that keeps both joints smooth. The corner point stays (a
"virtual sharp") on both edges' lines (or circles), so any dimension to it still holds: `rectangle r O 80mm 50mm` with
`fillet f1 r.p3 5mm` is still 80 by 50 overall. The fillet's points and its arc can be used like any other: `dim dx O f1.c 20mm`,
`dim distance f1.t1 p 10mm`, `coincident h f1.c` (a hole on the fillet centre), `tangent f1 k`. Line-line, line-arc and arc-arc corners
can be rounded. R can be `#i`, so it follows a parameter. A radius too large for the edges is refused with the edge it does not fit. The
editor's Fillet tool writes this statement.

## Profiles: outer loops and holes

The edges that are not construction must form closed loops. A loop inside another is a hole in it; a loop inside a hole is an island (a
region of its own); loops apart from each other are separate regions. Loops that cross are refused. An extrude of a sketch with several
regions makes one solid per region, as one compound result (the profile says how many: `regions`).

Edges that run from one loose end to another are open chains, not profile. Each open chain is a path: the `paths` output lists them in the
order their first ends were drawn, and `path` is the first one (a sketch with closed loops keeps its outer outline as `path`). A sketch of
open chains only still builds (its plane and paths are there for a sweep, a pattern along a path or weldment members), but its profile is
empty: an extrude, revolve, cut or loft of it says "This sketch is 2 open paths, not a closed profile (loose ends p1, p2, p3, p4): close its
outline to extrude it", and the sketch editor's status line says the same. A sketch of closed loops and open chains gives the loops as its
profile (with a warning that the open lines are left out) and the chains as its paths. A point where three or more edges meet, or an arc
whose two ends were solved onto one point, is still an error.

## Degrees of freedom, over-defined and conflicting sketches

The stored coordinates are the starting guess; the solver moves them as little as it can. The editor shows how many degrees of freedom are
left. A constraint that repeats what the others already fix makes the sketch over-defined: it still builds, the editor says
"Over-defined" and the profile carries a warning naming the repeated rule (delete it, or the other one). When the constraints cannot all be
met, the error names the constraint whose removal lets the rest be met first (when there are several, the one that moves the drawing least),
then the rules that are left unmet.

## Added in work package P3

Every statement below is new, or a new form of an old word told apart by its second word and its length, so a sketch written before
reads and builds exactly as it did. Shorthands are written out (`mtstudio/kernel/sketch_variants.py`) into plain statements whose
parts are named after the shorthand.

### Curves

```
bspline NAME [degree D] P1 ... Pn   a control-point spline (Pi are its poles), clamped, uniform knots, degree 3 unless given (1..9,
                                    lowered to n - 1 when there are fewer poles); P1 repeated last closes it
bspline NAME degree D knots K1 ... Km P1 ... Pn
                           the same with its own inner knots (m = n - D - 1, upwards between 0 and 1, each repeated at most D times; the
                           ends 0 and 1 are not written). The editor's Elevate degree writes one: an exact elevation repeats each inner
                           knot once more and adds a control point per span, the curve unchanged
weight E P W               bspline E is pulled towards its control point P by W (1 is plain, above 1 harder, below 1 less): a rational
                           spline, as AutoCAD's spline weight. Degree 2 over a square corner with the corner's weight cos 45 degrees
                           is exactly a quarter circle. The Spline weight tool writes it; weight 1 takes it away
conic NAME A T B RHO       a conic from A to B whose end tangents meet at T (a rational quadratic, weight RHO / (1 - RHO)):
                           RHO 0.5 is a parabola, below an ellipse (cos of half the turn gives a circular arc), above a hyperbola
text NAME P H "words" [font "Arial"] [angle D] [bold] [italic]
                           letters on a baseline from point P, capitals H tall (a length or #i), turned D degrees (or @i); each
                           closed outline is an edge NAME.g1, NAME.g2 ...; holes in letters are holes; `construction NAME` marks them all.
                           The font is found by Open CASCADE's font manager (Arial, Segoe UI, DejaVu Sans ... when none is named).
canvas NAME "image" U V W H [opacity O] [angle D]
                           a picture (a data: URL or a path) laid under the drawing, its lower left corner at U V, W by H: only drawn
                           by the editor, to trace over; the solver ignores it
infinite L [M ...]         construction lines drawn without ends
oneway L [M ...]           construction lines drawn from their first point on past their second, without a far end (rays)
```

### New ways to draw (shorthands)

```
line NAME midpoint M E                 a line from E through M to its mirror NAME.a; M stays its middle
rectangle NAME rotated P Q R           one side P-Q, the far side through point R (or rotated P Q H: H from it); corners NAME.p1..p4
rectangle ... round V                  any rectangle form with its four corners filleted (NAME.f1..f4)
rectangle ... chamfer V                any rectangle form with its four corners cut at 45 degrees, V along each side (NAME.f1..f4)
earc NAME C A B D T0 T1                part of the ellipse about C (half-axis A along D degrees, B across it) from parameter angle T0
                                       counter-clockwise to T1 (degrees): exact conic pieces NAME.k1 ... of up to 90 degrees, ends NAME.p0
                                       and NAME.pN; its points are fixed (placed, not solved)
eslot NAME C1 C2 W E                   a slot with half-ellipse ends: W wide, each end running E past its centre C1 or C2
circle NAME through P Q R              centre NAME.c
circle NAME diameter P Q
circle NAME tangent E F R [near U V]   radius R, touching lines/circles/arcs E and F
circle NAME tangent E F G [near U V]   touching three. Open CASCADE Geom2dGcc gives the solutions; the one whose centre is nearest U V
                                       (default: the middle of the named edges) is taken, then the solver keeps it touching
arc NAME through P M Q                 from P through M to Q (M stays on it)
arc NAME tangent E P Q                 from P, an end of line or arc E, leaving it smoothly, to Q
slot NAME centre M E W                 straight slot about its middle M, one end centre E
slot NAME overall P Q W                straight slot whose round tips are P and Q
slot NAME arc C P Q W [cw]             curved slot: its centre line runs about C from P to Q; arcs NAME.o (outer), NAME.i, ends NAME.k1, k2
slot NAME threepoint P M Q W           curved slot whose centre line runs from P through M to Q (centre NAME.c)
polygon NAME edge P Q N                regular N-gon with side P-Q, the polygon on its left
cline NAME P Q                         construction line
cline NAME horizontal P [L] | vertical P [L] | angle P D [L] | parallel E P [L] | perpendicular E P [L]
cline NAME offset E D [L]              parallel to line E, D to its left (D < 0: its right), held there by dim between
cline NAME tangent K P [near U V]      through P, touching circle or arc K (at NAME.t)
cline NAME tangentat K P [L]           touching K at its point P
cline NAME common K1 K2 [near U V]     a common tangent of two circles (ends NAME.a, NAME.b on them)
cline NAME bisector L M [L]            halving the angle between L and M, from where they cross
xline NAME ...                         as cline, and infinite
ray NAME ...                           as cline, from its first point on past its second without a far end (AutoCAD's RAY)
offset NAME D E1 [E2 ...]              lines, arcs and circles copied D away (NAME.e1 ..., corners NAME.q0 ...); a chain keeps its corners
                                       joined; D > 0 is left of the chain's direction, or outward for a closed chain; held by
                                       parallel + dim between (lines) and dim offset (arcs, circles), so D can be #i; a chain whose
                                       points are all fixed (a face outline brought in) gives fixed copies, written again at every
                                       solve, so they still follow D and the chain
offset ... free                        the copies stay where they land, with no link to the edges (break the link)
offset ... construction                the copies are construction (dashed, not part of the profile)
face NAME I [profile]                  (a sketch with references) the edges of reference solid I lying in the sketch plane: the outline
                                       of the face the sketch is on, exact lines and arcs that follow the solid (Convert Entities);
                                       construction unless `profile`
project NAME I [profile]               (a sketch with references) the outline of reference solid I seen square onto the sketch plane:
                                       visible edges and silhouettes; construction unless `profile`
silhouette NAME I [profile]            as project, with the hidden edges too
intersect NAME I [profile]             where the sketch plane cuts reference solid I
include NAME I [profile]               every edge of reference solid I, flattened straight onto the sketch plane
spun NAME I AXIS [profile]             the outline reference solid I sweeps spinning about AXIS, a line of this sketch, as fixed points
                                       joined by lines
                                       All six are worked out again whenever the solids change (ReferenceSketch).
divide NAME E N                        points NAME.q1 .. NAME.q(N-1) evenly along line or arc E (N points round a circle), held by `along`;
                                       on a spline the points are fixed where they fall
divide NAME E every L                  points every L along E from its start, as many as fit (AutoCAD's MEASURE; the last piece may be
                                       shorter)
equation NAME T0 T1 N "x(t)" "y(t)"    a spline through N + 1 fixed points of x(t), y(t) in metres (Python syntax; sin, cos, sqrt, exp, pi ...)
equation NAME X0 X1 N "y(x)" [construction]   the explicit form: y as a formula of x, x from X0 to X1; construction: a helper curve
aerofoil NAME P CODE CHORD [D]         a NACA 4- or 5-digit section (closed trailing edge), leading edge at P, chord along D degrees:
                                       splines NAME.u (upper) and NAME.l (lower) through fixed points
aerofoil ... [flip] [pivot F] [tol T]  flip: upside down; pivot F: P is the point F of the chord back from the leading edge (D turns
                                       the section about it); tol T: the fewest points whose splines follow the section within T
regular NAME L1 ... Ln                 a closed chain of lines held as a regular polygon (corners on construction circle NAME.c)
blend NAME E F [g2|g3|g4]              a bspline across the gap between the nearest ends of E and F, smooth at both (g2: curvature too;
                                       g3: also the rate of change of curvature; g4: one more derivative)
```

### Rules and modifications

```
tangent E F P              E and F touch at point P
concentric E F             circles, arcs or ellipses share a centre
collinear L M              M lies on the line through L
equallength E F [G ...]    lines, arcs and circles of one length along them (Equal curve length: a line as long as an arc)
bisect B L M               line B halves the angle between L and M
along P E T                P is T (0..1) of the way along line E (from its first point), arc E (by angle) or circle E (from the first axis)
smooth E F                 G1 at the end E and F share (lines, arcs, bsplines, conics)
curvature E F              G2 there: same tangent and the same curvature
dim offset E F V           the radii of circles/arcs E and F differ by V
fixcurve E                 curve E is held where it is (the editor writes it for Fix on a curve)
chamfer NAME E F D [D2 | angle A]
chamfer NAME P D [D2 | angle A]
                           cut the corner with line NAME from NAME.t1 (D back along E) to NAME.t2 (D2, default D, back along F;
                           or the angle A between E and the cut). Solved like a fillet: the corner stays on both edges' carriers.
region U V                 the profile is the closed region around U V that the curves cut the plane into (lines may cross and
                           run on past each other); several `region` lines join their regions (Open CASCADE splitter + fuse)
```

### What the editor gets back

`/api/sketch/solve` (editor_state) also returns `infinite` (lines drawn without ends), `regions` (polygons of the picked regions),
`canvases`, `inspect` ({loose_ends, branches, crossings}), `suggest` (rules the drawing nearly keeps and that the rest does not make
redundant: AutoConstrain) and `parts` (every edge with its kind and points, shorthand parts too).

### Exact profile segments

A loop segment may now be `{kind: 'bspline', poles, weights, knots, mults, degree, points}` (bsplines, conics, text outlines, region
edges). Consumers that only read lines, arcs, circles, ellipses and interpolated splines must add it (geometry_kernel._sketch_edge does).

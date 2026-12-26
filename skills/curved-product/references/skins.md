# Making a good skin

## A loft through sections

- Three sections make most bodies: the ends and the widest place. Draw them with the same pieces in the same order.
- Guides when the outline seen from the side or from above is given. Each guide must touch every section. Two guides, one each side, hold
  a shape better than four.
- At the middle plane of a mirrored form the sections must cross it square, or the two halves meet in a ridge. Draw the whole section when
  you can; mirror only what has to be drawn as a half.
- An end that closes to a round tip: stop the loft short with a small section and cap it, or use a SubD body. A loft to a point puckers.

## A SubD body

- Start with a box of control points and as few faces as you can. Move points; do not add them.
- Add a loop only for something you can name: the waist of the grip, the thumb rest.
- Crease last, and only real edges: the flat bottom, a rim. A creased flat bottom can be opened by the shell.
- Half a form: draw half the cage and set `mirror` (YZ, XZ or XY). Points on the plane stay on it, so the halves meet smoothly.
- A crease can be part-way: `weights` 0 to 1, one per crease, a soft edge between smooth and sharp.
- By hand: Solid > Edit cage shows the cage in the 3D view; drag points, edges or faces, insert a loop, crease an edge, mirror.
- Turn it into the body, then cut and shell it as any other.

## The curves first

- Few control points. A curve with three to five bends once or twice; one traced with fifty wobbles, and so does every surface on it.
- Rebuild a curve that was traced, projected, scanned or joined before it carries a surface. Read how far it strays.
- A groove or border that runs beside a seam: move the seam line over the skin, do not draw a second one.

## A skin through a net of curves

- When you know the shape both ways (the side line and the front line), draw a few curves along and a few across, and lay one skin through
  them all. Three each way is often enough.
- Every curve along must cross every curve across. Build both on the same points, so that they do.
- Near an edge that must run smoothly into a neighbour, the crossing curves must leave that neighbour smoothly too (a blend curve does).
  If they do not, the skin leaves them there, and the build says by how much.

## Surfaces joined by blends

- Make the big surfaces first, larger than they need to be, so that they run past each other. Trim them back, then blend the gap.
- Plan patches with four sides. A patch with three sides or five wrinkles at a corner: trim a four-sided one instead.
- Say for every edge what it is: sharp, tangent (G1) or with the same curvature (G2). Matte and small: G1. Glossy or large: G2.
- Two surfaces that should join must be built on the same curve: take it off the first surface's edge (an edge curve), do not draw it twice.
- When a blend bulges or fails, look at the surfaces beside it. Their edges are uneven, or the gap narrows to nothing.
- The build warns when a join misses what you asked for. Believe it: change the edges, not the tolerance.

## A thin open part

- One surface, trimmed to its outline, then thickened to one side. Choose the side that keeps the visible face where you drew it.
- A skin with a sharp corner can be thickened, as long as its pieces are sewn into one. Sewing says when they did not join.

- Some places need more wall (a boss, a hinge, a hearing aid)? Thicken takes places and a thickness for each, and runs smoothly between them.

## Which to change when it looks wrong

| What you see | What is wrong |
|---|---|
| A crease along the whole body | a corner in the sections, or sections that start at different sides |
| Waves between sections | too many sections, or one that does not belong |
| A twist | one section runs the other way round, or starts elsewhere |
| Bands crowd together in one place | the curve tightens there: move one point, not five |
| Bands break at a seam | the two surfaces are only tangent: ask for curvature, or move the seam to a hard line |

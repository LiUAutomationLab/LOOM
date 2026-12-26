# A skin from several patches

When one loft or one SubD body cannot make the form (a mirror housing, a car panel, a hood with a sharp feature line), lay it out as a few
four-sided patches. The layout decides the quality; the points come after.

## Plan the patches

- Four sides each. Draw the layout on the form first: big patches where the form is calm, small ones only where it changes fast.
- Name each edge between two patches before you build: **sharp** (a feature line you want to see), **tangent** (G1, bands bend at the
  edge) or **curvature** (G2, bands run straight across). Most inner edges are tangent; glossy or large parts want curvature.
- A three-sided corner (a triangle in the layout) is never a patch: make the four-sided patches run past it and trim the corner off.
- Fewer patches is better. Four that join well beat ten that each fit a little better.

## Build too large, then trim

- Make every patch run 5 to 10 mm past the edge the part will have. The patch's own edges are never the part's edges.
- Cut the outline from the joined skin with `TrimSurface` (curves drawn flat, `plane` to push them along, `keep` a point in the middle).
- The outline's corners come out as drawn: a `RoundedPolyline` that starts mid-side rounds all four.

## Control-point patches

`ControlPointSurface` is a patch drawn by its grid of points (`columns` per row), degree 3 each way unless you need more.
- **Tangent across an edge**: the two patches share the row on that edge, and the rows either side of it lie in one straight line with it.
- **Curvature across an edge**: as for tangent, and the next rows out are spaced alike on both sides.
- **Sharp**: the patches share only the edge row.
- Move points by hand with Surface > Edit points: one point, a whole row or a whole column, in the screen or along the surface's normal.

## Tidy the surfaces

- `RebuildSurface` refits a surface with fewer, evenly spread points (it says how far it moved: `deviation`). Use it on a lumpy imported
  or fitted surface before you edit it by its points.
- `MergeSurfaces` makes two patches that meet along an edge into one surface with no seam. Do it when no line may show there; its
  `deviation` says how far the merged surface is from the two.
- `SewSurfaces` joins patches and keeps their edges: use it where an edge is meant to stay sharp.

## Worked example

`examples/mirror_back_patches.mt`: the back of a door mirror housing as four control-point patches with tangent inner edges, built 10 mm
too large, merged into one surface, trimmed by a rounded outline and thickened inward.

## Check

- `surface.joints` on the sewn skin: every inner edge you called tangent or curvature has no crease.
- `view_look` with `stripes=true`: bands run on across every edge you did not call sharp.

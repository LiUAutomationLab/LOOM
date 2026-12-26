# Sweeps and lofts: which class for which shape

A swept or lofted part is still built the part-modelling way: decide the sections and the path first, sketch each once, one feature
makes the body, holes and fillets after. Only the base feature changes.

## Pick the feature from what the part's shape is

| The shape | Feature | How it is given |
|---|---|---|
| One section along a path (a handle, a rail, a bar, a channel, a gasket bead) | `Geometry.Solids.Sweep` | `profile` = a sketch's profile (drawn anywhere: it is moved to the path's start, square to it), `path` = a curve |
| A named tube or bar section along a path (round, oval, aero, rounded rectangle), maybe changing size | `Geometry.Solids.ShapedTube` | `path`, `section`, `width`, `height`, `wall`, `endWidth` |
| A round bar or tube bent through points | `Geometry.Weldments.BentTube` | `points`, `diameter`, `wall` (0 solid), `radius` |
| Different sections along a path (a horn, a duct that changes shape as it bends) | `Geometry.Solids.SweepSections` | sections drawn square to the path where they apply |
| Straight run through sections on parallel or turned planes (a duct transition, a hull, a fuselage) | `Geometry.Solids.LoftSketches` | `profiles` = sketch profiles in order, 2 to 64, each on its own plane |
| Round sections only (a bottle, a tapered tube, a nose cone) | `Geometry.Solids.LoftSolid`, or a revolve | circles in order; a bottle with a round outline is a half-section revolved (skill turned-part) |
| Smooth sections whose skin must follow rails (a handle that swells); a whole product with a free outside is skill curved-product | `Geometry.Solids.GuidedLoft` | `profiles` and `guides` touching every section |
| A section swept along a path and added to or cut from a body | `Geometry.Operations.FeatureSweep` (`operation` add / cut), or Sweep with `operation` join / cut and `targets` | |
| A hollow part (a duct, a bottle) | the solid first, then `Geometry.Operations.ShellSolid` (open faces = the ends), or `wall` on Sweep / ShapedTube | |

## The path

- `Geometry.Curves.RoundedPolyline` (`points`, `radius`): straight runs joined by tangent arcs. The path for bent bars, handles and
  rails: the corners are exact arcs and the sweep follows them.
- A spline through points (`Geometry.Curves` interpolated curves) for a free-form path.
- A sketch's `path` output (an open chain of lines and arcs in one sketch) works when the chain is all lines or all one arc; a chain
  that mixes lines and arcs does not sweep today (reported 2026-12-07): use RoundedPolyline for a line-arc-line path.
- The section must stay smaller than the tightest bend radius, or the sweep folds into itself.

## Sections

- Each loft section is a closed sketch on its own plane: `Geometry.Planes.OffsetPlane` along the run (`distance` from a base plane),
  the sections in order from one end to the other. The same statement names in every section (`rectangle s centre O ...`) keep them
  easy to read; LoftSketches keeps the lines and arcs of outlines
  that match edge by edge (round the same corners in every section): smooth, exact faces. Sections that differ in shape (a square to a
  circle) are joined by flat strips, `points` of them; leave it at 64, because every later cut gets slower with more.
- Dimension the sections from parameters (`inputs.inlet`), so the part changes by its sections.

## Check the volume

- Measure with `geometry.mass`; do not work the volume out by hand.
- A sweep of one section: the volume grows with the path; lengthen the path and measure again: it should rise in step.
- A loft: its volume lies between the volumes of prisms of its smallest and largest section over the same height.
- A revolved shape: `part.shape` gives the box; the volume is less than the cylinder of that box and more than zero at every section.

## Worked examples

- `examples/sweep_handle.mt`: a U grab handle, a 12 mm circle swept along a RoundedPolyline (60 x 60 mm, corners R15). 18901.4 mm3.
- `examples/loft_duct.mt`: a duct block lofted from a 60 mm square to a 30 mm square 80 mm above it (an OffsetPlane). 168000 mm3.

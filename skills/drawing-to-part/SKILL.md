---
name: drawing-to-part
description: Read a part from an engineering drawing (views, third-angle, axes, origin) and build it, checking the volume by hand first. Use when the task comes with an engineering drawing (an image or PDF of views) and the part must be modelled from it. Not for making a drawing of a model (assembly-drawings for an assembly).
when: [drawing, engineering drawing, attached drawing, drawing views, front view, top view, side view, third angle, first angle, pictorial view, read every size, blueprint]
unless: [make a drawing, create a drawing, draw a drawing, drawing of this, drawing of the, a drawing with, drawing sheet]
tools: [mt.grammar, mt.describe_class, sketch.solve, drawing.features, draft.insert, draft.state, draft.measure, draft.verify, draft.validate]
checks: [model.builds, geometry.mass.volume, model.tree_style]
uses: [part-modelling, sketch-language]
---
# Building a part from an engineering drawing

Read the drawing into sizes and FEATURES first (the base outline, then holes, pockets, slots, fillets, with which ones repeat or are
symmetric), check the sizes against the stated volume by hand, then build the part with the part-modelling method: one base outline
from the view that shows most of the shape, named features, mirror and pattern for repeats, fillets last.

## Reading a part from an engineering drawing

Write the reading as the INTENT block of skill design-intent: interfaces (holes, bores, mating faces), process (a drawing's notes,
material and tolerances usually say machined, sheet or welded), datums (the drawing's datum letters), and the feature plan.

Drawings show a front view, a top view and a side view (third-angle: the top view is above the front view, the right view to its right)
and usually a pictorial view. Take x as width (left to right in the front view), y as depth (front to back) and z as height. Check every
size against the stated volume before finishing: compute the volume of your reading by hand (boxes, prisms, cylinders) first; when it
does not match, re-read the drawing (most misses are one misread dimension or a hidden step) instead of guessing numbers.

## Views, axes and the origin

- Third-angle projection (common in the US) puts the top view above the front view and the right view to the right. First-angle
  (common in Europe) swaps them: the top view is below, the right view on the left. The title block's projection symbol says which;
  read it before assigning views.
- The front view gives x (width) and z (height); the top view gives x and y (depth); the right view gives y and z. A size shown in two
  views must agree: if it does not, one of your readings is wrong.
- Hidden lines (dashed) are edges behind the surface: a hole, a pocket or a step you cannot see from that side. Centre lines (chain lines)
  mark holes and symmetry: a hole's position is measured to its centre.
- Put the part's origin where the drawing marks it (a datum, a 0 dimension); otherwise on the part's symmetry (skill part-modelling);
  only a part with neither gets it at the front view's bottom-left corner.
  Sketch the front view on the XZ plane (u = x, v = z); a positive XZ extrude goes toward -y, the viewer.
- Sizes are millimetres unless the title block says inches; a diameter is marked with a circle-slash (radius = half of it).
- Repeats: a dashed or chain circle through hole centres is a pitch (bolt) circle, not material; TYP or nX means the feature
  repeats: draw one, then part_pattern it. A sheet HINT names a feature. Write every size with mm (`4mm`): bare numbers are metres.
  Volume off by over 20 %: re-read, do not ask. More in reference repeats.

## Check the volume by hand before finishing

For the CHECK only, split the part into prisms (an outline's area times its depth) and cylinders, add them and subtract the holes and
pockets. This split is arithmetic, not the tree: build the part from its features (one outline extruded, then cuts and holes), never
as the boxes you added up. Do this before building, and compare the model's measured volume (`draft_measure geometry.mass`) after each feature. When the totals
differ, find the feature whose share is off rather than nudging numbers until they match.

## Validate against the drawing before finishing

List every dimension the drawing states; validate (`draft_validate`: it measures the part against the spec, or against the dimensions
you list as name, value, a point inside the feature and the axis); fix the mismatches it names and validate again. Do not finish while
one is open: say which, if you cannot fix it.

## Worked example: a guide block read from three views

`examples/guide_block.mt`: a T-shaped block 70 wide, 40 deep and 40 high with a groove along its bottom and a 12 mm hole down through
the stem, shown hidden in the front view. The comments at its top show the reading (which view gives which sizes, the origin, the depth
direction) and a volume check: `geometry.mass` before and after the hole falls by about the hole's material, and the whole matches the outline's area times its depth. The whole front
view is one outline (the groove is a notch in it), extruded once; the hole is a circle on XY cut through all.

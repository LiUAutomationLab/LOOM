---
name: shape-recipes
description: Ready ways to make the shapes that make a product look finished, each with a small working MT file - a body from two views, a ridged bar, a turned ring whose lip hides a joint, a strip drawn curved, a row of stitches, a polished bevel, print on a face - and the order to work in. Use when a part comes out as a plain block, plate or tube where the real one is faceted, tapered, curved, sewn or printed, or when a chamfer, a bend or a join keeps failing. Not for a flowing outside all over (curved-product), one rounded edge (solid-fillet-edges) or planning the parts (design-architecture).
when: [shape recipe, faceted pointer, with a ridge, ridge along the middle, trim strip, decorative ring, two views, body from two views, faceted, facet, ridge, ridged, bezel, trim ring, lip over, strap, stitched, stitching, seam of thread, printed text on, printed marks, polished bevel, looks like a block, looks plain]
says: [looks like a toy, looks unfinished, look professional, more realistic, too blocky]
tools: [part.sketch, part.extrude, part.cut, part.join, draft.insert, mt.describe_class, draft.verify, view.look, skill.read]
checks: [model.builds, part.shape]
kinds: [part]
uses: [sketch-language]
---
# Shapes that look finished

`skill_read shape-recipes` with `examples` gives the files named below. Each builds as it stands and takes its sizes from parameters:
copy the steps into your part and change the corners.

## Which recipe

| The real part | Recipe | Example |
|---|---|---|
| has one outline from above and another from the side (a lever, a case, a handle, a lug, a bracket arm) | **Two views, keep what both share**: extrude the outline from above, extrude the outline from the side across it, `BooleanIntersection` | `lever_from_two_views` |
| is a slim bar that catches the light (a pointer, a marker, a trim strip, a blade) | **Ridged bar**: a tapered flat blank and a roof-shaped prism along it, intersected | `ridged_bar` |
| is a ring round a glass, a hole or a joint | **Ring with a lip**: one section, revolved; the lip reaches in over the part below and hides the seal and the gap | `ring_with_lip` |
| is flexible and used bent (a strap, a handle, a seal, a cable tie) | **Draw it bent**: two arcs about one middle in the side view, then the width. Holes and seams go in after | `curved_strip` |
| is sewn | **One stitch, repeated**: about the bend axis on a curve, along a line on a flat part. One part of separate bodies | `skill_read shape-recipes` with `reference=stitched-seam` |
| carries print (a scale, a name) | **Print is a part of its own**, 0.02 to 0.1 mm thick, lying on the face, in its own colour. Marks: one mark patterned round the axis. Words: `TextProfile`, extruded by the thickness of the ink. Never cut it in unless the real one is engraved | |

## The order of work

1. **Main shape** first, from the recipe, with its shared sizes.
2. **Bevels and roundings on that bare shape**, before anything is joined to it. A chamfer fails where a flat face runs on a tangent into a
   curved one; before the join that edge is one clean line. If it still fails, draw the curve as one arc, or draw the bevel in the section.
3. **Joins**: bosses, feet, necks. Let a joined body go a little into the other, never flush against it: faces that only touch do not fuse.
4. **Cuts and holes** last, so a later join cannot fill them.
5. **Material and finish**.

An outline of many corners is one call: `part_sketch(corners=["0, 0", "length, 0", "length, height - 2 mm round 3 mm", "0, height"])`; with
`turn="v"` the same list is a turned section. Each corner then follows its sizes.

## What makes it look finished

- **Edges that catch light.** No visible edge of a real product is perfectly sharp: a narrow bevel or rounding (0.2 to 1 mm) on every edge one sees.
- **Lines that run on.** A side flows into a lug or an arm on a tangent; a shape stuck on a drum with a corner reads as a toy.
- **Joints covered.** A lip, a flange or a step hides the seal, the gap and the end of a screw. Loose rings one inside the other do not.
- **Gaps of one width** all round, and the same at every joint.
- **Contrast.** Polished beside brushed, dark beside light: one finish all over hides the form (skill colours-and-materials).
- **Nothing stops short**: a pointer reaches its scale, a cover reaches its edge, a strap is padded where it is held.

## When a step fails

- "did not produce a valid solid" from a bend of a finished part: draw it bent (`curved_strip`), then cut the holes.
- A join that leaves two bodies: they only touch. Overlap them by a tenth of a millimetre or more, or draw both in one section.
- An intersection that comes out empty: the two blanks do not cross. Give the side blank a plane beside the part and a depth through all of it.

## Check before you finish

- `model.builds` without warnings; `part.shape`: one body (print and stitches: as many as there are pieces).
- `view_look` from iso and from the side: would you know what it is without its name?

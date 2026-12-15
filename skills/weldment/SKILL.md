---
name: weldment
description: Model a welded frame: a skeleton sketch of centre lines, standard sections along it as members with mitred or butted joints, then caps, gussets, plates, welds. Use when a frame or structure is welded from standard sections: tubes, angles, channels, beams, with gussets, caps and welds. Not for one bent bar or handle (part-modelling: BentTube or Sweep) or a bolted assembly of plates (fasteners-and-standard-parts).
when: [weldment, welded frame, steel frame, tube frame, frame members, welded structure, structural member, square tube, box section, rectangular tube, skeleton, cut list, gusset, end cap, steel stand, steel rack, tube stand, tube rack, chassis, welded, steel angle, shs, rhs, weld, fillet weld, weld beams, end caps]
says: [fillet weld, fillet welds]
tools: [mt.describe_class, mt.find_class, sketch.solve, draft.insert, draft.verify, draft.measure, skill.read]
checks: [model.builds, geometry.mass.volume, model.tree_style, sketch.validity, weld.coverage, structure.frame]
kinds: [part, assembly]
uses: [part-modelling, sketch-language]
---
# A weldment: skeleton, members, then the bits welded on

A fabricator works from a cut list: lengths of standard section, with the end cuts. The model gives that list when it is built the way
the frame is designed: centre lines first, a standard section along them, joints decided by the member feature.

## The method

1. **Skeleton**: the centre lines of the members as one sketch on the frame's plane (or a 3D sketch for a space frame): the outer
   rectangle, rails and braces. A rail ending on a side uses `online P L`. The sketch's `lines` output lists every drawn line;
   construction lines are left out.
2. **Members**: `Geometry.Weldments.StructuralMember` with `paths = skeleton.lines`, a standard `size` (`"SHS 40x40x3"`, `"RHS 60x40x3"`,
   `"L 40x40x4"`, `"UPN 80"`, `"IPE 100"`) and `corner` (`miter` for a frame corner, `butt` / `butt2`); a line that ends on the side
   of another stops at its face (`tee square`) or is coped to it (`tee cope`, tube on tube). One member set per section size.
3. **Trim and extend** a member end to a plane with `TrimExtendMember`.
4. **Plates and caps**: `EndCap` on open tube ends, `Gusset` in a corner, `BasePlate` / a sketched plate extruded for feet and tabs.
5. **Welds**: `WeldAtContact` between two parts that touch (it finds the contact), or `WeldBead` along an edge.
6. **Each member stays its own body**: do not union the frame; the cut list, the weights and the drawing need the members.

## What not to do

- Boxes or cylinders placed for the tubes: no section, no end cuts, no cut list.
- One member set per line: one `StructuralMember` over all lines of a size lets it work out every joint.
- A closed sketch outline as a curve member (`curves = [skeleton.path]`): members run along open curves; use `skeleton.lines`.

## Worked example

`examples/gate_frame.mt`: a 1000 x 800 gate frame. One skeleton sketch (a rectangle and a middle rail held on the sides with `online`),
one StructuralMember of SHS 40x40x3 along `skeleton.lines`: four mitred frame members and a rail butted square between the sides,
five bodies. Volume 444 mm2 x (3600 + 960) mm = 2024640 mm3.

## Check before you finish

Run each with `draft_measure` (design agent) or `measure` (Chat); a person can rerun any with `/check <id>`.

- `model.builds`: no warnings; one body per member (a 4-sided frame with a rail is five), plus each plate, cap and weld.
- `section.properties` (`plane`, `at`, `body`): a member's second moment and section modulus, for a hand check of bending stress.
- `geometry.mass`: the section area (from its size: SHS 40x40x3 is 40^2 - 34^2 = 444 mm2) x the members' lengths along the centre
  lines, plus the plates.
- `weld.coverage`: 0 `unwelded_joints` when the frame is welded (a frame that is bolted says so, and has its fasteners).
- `structure.frame`: when the task gives a load, the safety factor is above what it asks (1.5 if it does not say) and the frame is
  `stable` on its supports.
- `model.tree_style`: 0 issues (no boxes for tubes).

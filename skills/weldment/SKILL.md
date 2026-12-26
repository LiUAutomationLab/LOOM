---
name: weldment
description: Model a welded frame: a skeleton sketch of centre lines, standard sections along it as members with mitred or butted joints, then caps, gussets, plates, welds. Use when a frame or structure is welded from standard sections: tubes, angles, channels, beams, with gussets, caps and welds. Not for one bent bar or handle (part-modelling: BentTube or Sweep) or a bolted assembly of plates (fasteners-and-standard-parts).
when: [weldment, weld joint, weld parts, weld to the plate, fillet weld round the foot, welded plates, welded assembly, welded frame, steel frame, tube frame, frame members, welded structure, structural member, square tube, box section, rectangular tube, skeleton, cut list, gusset, end cap, steel stand, steel rack, tube stand, tube rack, chassis, welded, steel angle, shs, rhs, weld, fillet weld, weld beams, end caps]
says: [fillet weld, fillet welds]
tools: [part.component, assembly.attach, mt.describe_class, mt.find_class, sketch.solve, draft.insert, draft.verify, draft.measure, skill.read]
checks: [model.builds, geometry.mass.volume, model.tree_style, sketch.validity, weld.coverage, structure.frame]
kinds: [part, assembly]
uses: [part-modelling, sketch-language, assembly-mating]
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
5. **Welds**. Two parts of an assembly (files of their own, or Components): one line, `weld rib to plate size 4 mm;`. It lays a bead along every
   edge where they touch and holds them together. It moves nothing, so the order is: put the rib on the plate, then weld, once. In a draft:
   `assembly_attach(part="rib.bottom", to="plate.top")`, then `draft_apply(command="module.mate", params={"line": "weld rib to plate size 4 mm;"})`. The beads are `rib_weld.beads`: give them as an output.
   Bodies inside one part: `WeldAtContact` between two that touch, or `WeldBead` along an edge.
6. **Each member stays its own body**: do not union the frame; the cut list, the weights and the drawing need the members.

## What not to do

- Boxes or cylinders placed for the tubes: no section, no end cuts, no cut list.
- One member set per line: one `StructuralMember` over all lines of a size lets it work out every joint.
- A closed sketch outline as a curve member (`curves = [skeleton.path]`): members run along open curves; use `skeleton.lines`.

## Worked example

`examples/gate_frame.mt`: a 1000 x 800 gate frame. One skeleton sketch (a rectangle and a middle rail held on the sides with `online`),
one StructuralMember of SHS 40x40x3 along `skeleton.lines`: four mitred frame members and a rail butted square between the sides,
five bodies. Volume 444 mm2 x (3600 + 960) mm = 2024640 mm3.

`examples/welded_rib.mt`: a rib on a base plate, each a Component, fixed with one mate and held with one `weld` line.

## Check before you finish

Run each with `draft_measure` (the same tool is `measure` in the Chat; either name works); a person can rerun any with `/check <id>`.

- `model.builds`: no warnings; one body per member (a 4-sided frame with a rail is five), plus each plate, cap and weld.
- `section.properties` (`plane`, `at`, `body`): a member's second moment and section modulus, for a hand check of bending stress.
- `geometry.mass` (and `section.properties` for a member's section area): the frame's mass grows with the members' lengths, plus the
  plates; measure, do not add it up by hand.
- `geometry.interference`: 0 overlaps. A part that stands in another, or that is in the model twice, shows here.
- `assembly.mates`: 0 issues when the weldment is an assembly of parts; a part held only by its weld reads as welded.
- `weld.coverage`: 0 `unwelded_joints` when the frame is welded (a frame that is bolted says so, and has its fasteners).
- `structure.frame`: when the task gives a load, the safety factor is above what it asks (1.5 if it does not say) and the frame is
  `stable` on its supports.
- `model.tree_style`: 0 issues (no boxes for tubes).

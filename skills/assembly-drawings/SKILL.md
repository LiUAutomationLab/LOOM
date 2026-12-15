---
name: assembly-drawings
description: Make an assembly drawing in MT: views that show how the parts fit, a parts list from the components, balloons by item number, and only the overall and assembly sizes. Use when a drawing of an assembly is asked for (general arrangement, parts list, balloons, exploded view), not a part drawing, and not for reading a drawing to build a part (drawing-to-part).
when: [assembly drawing, general assembly drawing, general arrangement drawing, balloon, item number, exploded view, exploded drawing, assembly sequence, interface dimensions, section through the joints]
tools: [mt.describe_class, mt.find_class, draft.insert, draft.state, draft.measure, draft.verify, drawing.features, drawing.try_edit, skill.read]
checks: [model.builds, geometry.mass.volume, geometry.interference, drawing.redraw, drawing.layout]
kinds: [drawing]
uses: [assembly-structure]
---
# Assembly drawings

An assembly drawing answers three questions for the person who puts the product together: **how it goes together**, **what the parts
are**, and **how many of each**. It is not a part drawing: a part's own sizes (a bore, a wall, a fillet) belong on that part's drawing.
On the assembly drawing go the overall sizes (envelope, for packing and fitting into the next level) and the sizes that only exist
between parts: a fit, a clearance, a seating depth, a position along an axis.

In MT a drawing is a document file (`role Document; profile draw;`) in `<project>/Drawings/`, `about` the assembly model. The engine
(`mtstudio/kernel/drawing_sheet.compose_sheet`) reads the parts list, the balloons, the interfaces and the exploded view from the
**model**: you choose the views and switches, the model supplies the content. A good assembly drawing therefore starts with a good
assembly model (skill assembly-structure).

## The method

1. **Model first.** One output per component, in the order the parts go together (the base part first). Each component carries a
   material (`Geometry.Operations.AssignMaterial`) and a part number (`Geometry.Operations.SetProperty`, name "Part number"); a part
   used twice is one class placed twice (one BOM line, QTY 2). Parts that overlap make the sheet warn `Parts 1 and 4 overlap`; fix
   the model (`geometry.interference`), do not draw over it.
2. **Start from the assembly template**: Documents > Drawing > New on an assembly (`studio_drawings.new_drawing`, which writes
   `new_drawing_source(..., assembly=True)`): `documentType "Assembly drawing"`, hidden lines off, `views { view V1 front; view V4 iso;
   sections none; details none; }`, `annotations { dimensions overall; bom components; }`.
3. **Views that show the fit**: the front view (the side the parts stack in) and one pictorial: `iso` for the assembled product, or
   `exploded` to show the order and the direction each part goes on. A sheet has ONE pictorial (iso or exploded); for both, make two
   drawings. Add `view V2 top;` only when it shows a size or a part the front does not.
4. **Parts list** `bom components;`: one line per component output, identical components counted, numbered in assembly order.
5. **Balloons** come with the list: one per line, on the front view, or on the exploded view when there is one. You do not place them.
6. **Sizes**: `dimensions overall;` gives the envelope (width and height on the front view, depth on the top view). The mates (offset
   along each joint axis) and how each pair of parts meets (contact, gap, interference) are stated in the INTERFACES table.
7. **Sequence** (optional) `sequence on;`: a table of the components in build order, the joint that placed each, its screws.
8. **Notes**: assembly instructions only (torques, adhesives, "crimp the crown onto the liner"), never part sizes or finishes.
9. **Check**: the render has no problems and no overlap warning; every BOM line has a balloon; the sizes on the sheet are only the
   overall and interface ones.

## What an engineer needs, and how to write it in MT today

What each thing an assembly drawing needs (views, exploded view, parts list, balloons, interfaces table, sequence, overall dimensions) is written as in an MT drawing file, and what is not there yet, is in the reference file syntax (`skill_read assembly-drawings` with `reference=syntax`).

## Worked assembly: the Bottle

The Bottle assembly drawing, its source and what it renders, is in the reference file bottle (`skill_read assembly-drawings` with `reference=bottle`).

## Worked example: a shaft support

`examples/shaft_support.mt`: a plate (SS-01, steel) with a bore, a shaft (SS-02) down the bore 25 mm under the plate, and one collar
class (SS-03, brass) placed twice, on each face of the plate, all by RigidJoints. Volume 43083.5 mm3. A drawing of it with
`views { view V1 front; view V2 top; view V4 exploded; sections none; details none; }` and `annotations { dimensions overall;
bom components; sequence on; }` gives the envelope 80 x 60 and 40, the BOM `1 1 SS-01 - Plate`, `2 1 SS-02 - Shaft`,
`3 2 SS-03 - Collar`, three balloons, INTERFACES 1-2, 1-3, 2-3 contact and "2 mate offset -25 mm", and the sequence. With `bom parts`
the same model lists the collars as two lines (1 and 4), numbered lowerCollar, plate, shaft, upperCollar.

## Faults

- **Part sizes on the assembly**: `dimensions auto` on an assembly dimensions every part's features (the Bottle's flutes, every
  bore); the redraw test then counts Ø12, Ø24 ... as missing. Use `dimensions overall`.
- **Two pictorials**: `iso` and `exploded` on one sheet is a problem ("a sheet has one pictorial view").
- **`bom on` for an assembly**: lines per body, alphabetical numbering, the same part twice. Use `bom components`.
- **Hand balloons or a tables block**: planned syntax, ignored with a warning. The BOM and balloons come from the model.
- **A part with no material or part number**: the MATERIAL column says "-" and PART is only the output name. Set them in the model.
- **Drawing over a clash**: an `interference` row or an overlap warning is a model fault; fix the assembly first.

## Gaps (what the engine cannot do for assemblies yet)

What the drawing engine cannot do for assemblies yet is listed in the reference file gaps (`skill_read assembly-drawings` with `reference=gaps`).

## Check before you finish

Run each with `draft_measure` (design agent) or `measure` (Chat); a person can rerun any with `/check <id>`.

- The assembly model builds, its volume is the sum of the parts (`geometry.mass`), and `geometry.interference` shows no overlap.
- The drawing renders with no problems and no overlap warning; the BOM has one line per component with QTY, material and part number.
- Every BOM line has a balloon on the front or exploded view.
- The only sizes are the envelope and the INTERFACES rows; the notes are assembly instructions.

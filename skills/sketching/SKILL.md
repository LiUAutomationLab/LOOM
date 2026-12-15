---
name: sketching
description: How a draftsman sketches so the sketch is right first time and still right after the design changes - plane and references, the simplest profile the feature needs, relations before dimensions, which sizes to dimension and from which datum, baseline or chain, patterns by pitch, sizes linked by named parameters, fully defined, then a flex test. Use when drawing or changing a sketch or profile - a symmetric outline, a revolve profile, an offset wall, loft sections, a layout sketch that drives several parts, a sketch that must be fully defined or follow global variables, or one that breaks when a size changes. Not for the statement syntax (sketch-language), the order of features in a part (part-modelling), or features that need no sketch such as holes, fillets and patterns (part-modelling, solid-fillet-edges), or reading sizes off a drawing (drawing-to-part).
when: [fully defined, fully define, under defined, over defined, symmetric about, revolve profile, sketch profile, profile sketch, offset wall, constant wall, offset outline, loft sections, two sections, layout sketch, skeleton sketch, drives both, edit the sketch, change the sketch, sketch dimension, sketch dimensions, sketch names, flex, flex test, survives, sketch breaks, global variable, global variables, design variable, linked dimensions, dimension the sketch, dimensioning, baseline dimension, chain dimension, reference dimension, driven dimension, dimension datum, sketch datum, sketch pattern, pitch, dimension sketch, sketch dimension parameter, dimensions sketch need]
tools: [mt.find_class, mt.describe_class, sketch.solve, draft.insert, draft.set_input, draft.set_parameter, draft.state, draft.measure, draft.flex, skill.read, mt.reference]
checks: [sketch.validity, model.builds, part.shape, geometry.mass.volume, model.tree_style]
uses: [sketch-language, part-modelling]
---
# Sketching the way a draftsman does

A sketch is right when it makes the feature asked for AND still makes it when a size changes. This skill is the judgment for choosing
among the sketch tools; which statements exist and what each class takes come from sketch-language and `mt.find_class` /
`mt.describe_class`, never from memory.

## Before drawing

1. **Purpose.** Name the feature the sketch drives and what it must stay related to. A feature that needs no sketch (hole, fillet,
   chamfer, shell, pattern, mirror, thread) is made as that feature. Intent unclear (which face it measures from, symmetric or not,
   a size)? Do not guess: one question, or one stated assumption (skill working-with-the-designer).
2. **Edit or redraw.** A sketch for this shape exists: change its value, relation or entity; keep its module name and the entity
   names other features read.
3. **Where it lives.** Datum planes, the origin and named reference geometry first; a model face only when the sketch belongs to it.
   The first sketch's plane is the one the part's main outline is true shape on, as the part stands (plan on XY, front on XZ): pick it
   so no later rotate is needed, and draw it so the part sits on the ground (z >= 0).
   Bring existing geometry in by projecting it (ReferenceSketch), not by retyping numbers. Several parts that must line up read one
   **layout sketch**, never each other.

## Drawing

4. **Strategy for the shape.** Shape tools (rectangle, slot, polygon, circle), not loose lines. Symmetric: centre lines (the axes H and
   V through O) and symmetric relations. Constant wall or clearance: offset. Complex outline:
   simple overlapping shapes. One idea per sketch.
5. **The profile the feature needs.** Extrude and cut: closed loops, islands inside. Revolve: half the section on one side of a
   centre-line axis. Sweep: path and section apart. Loft: one section per plane, same entity count and start corner. Rib: open.
   Per feature: `skill_read sketching` with `reference=profiles`.
6. **Make-able.** Leave room for the process: cutter radius in pocket corners, slots at least a cutter wide, bend radius, even walls.

## Defining

7. **Intent before size.** Relations first (coincident to the origin, symmetric, equal, tangent, horizontal, vertical), then one
   dimension per size, never typed coordinates.
   - **Which sizes:** the ones that mate, fit or are checked. A size that follows from others is not given again.
   - **From where:** the datum, drawn on O: the centre line when symmetric, else the edge it is located by. Baseline, not chain: every
     hole from the same datum.
   - **Repeats:** pattern by pitch and count, none on copies.
   - **Driven by named parameters:** `#i` reads `dimensions[i]`, `%0` reads `counts[0]`; a size that follows is an expression there.
     `ref dx h1 h3` shows a size without driving it.
   More: `reference=dimensioning`.
8. **Recovery.** Over-defined: remove the relation or dimension that repeats another, never add more. Will not solve or flips: the
   last relation added, a dimension's direction, a near-zero entity. Under-defined: tie what still moves to intent, not to a number.
   Steps: `reference=recovery`.

## Done means

9. **Valid, then flex.** Closed where it must be, nothing stray, fully defined. Then flex each driving parameter: `draft_flex` (a run)
   or `flex_check` (the Chat) sets nearby values on a copy, rebuilds and compares; the draft is kept. A break means a typed number
   where a relation or parameter belongs. Then check the feature against the task.
10. **Mistakes seen in runs.** `circle C R` takes the radius; a shoulder drawn as one slanted line; a sketch at world zero that belongs
    on a face; loft sections with different entity counts; bare numbers are metres.

## Examples

`examples/`: plate_symmetric_slots (symmetry rules, two dimensions place four slot ends), revolve_flanged_hub (half section and
axis), sleeve_offset_wall (offset), two_parts_layout (one layout, two parts), row_datum_holes (baseline),
tooth_pattern_linked (pitch, linked sizes). A loft and an edit that keeps names:
`reference=examples`.

## Check before you finish

`draft_measure` in a run, `measure` in the Chat; a person reruns them with `/check <id>`.
- `sketch.validity`: unsolved 0, open profiles 0, free degrees 0.
- `model.builds`, `part.shape` (bodies and holes as asked), `geometry.mass` (volume as worked by hand), `model.tree_style` 0.
- The flex test on each driving parameter holds.

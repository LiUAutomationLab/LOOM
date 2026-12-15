---
name: editing-imported-models
description: Change a part that came in from another CAD program as a STEP file - decide whether to keep the exact body and add MT features to it, convert or rebuild it as MT features, or repair it; say what the import lost (feature history, sketches, parameters, design intent, face names) and what it kept (exact geometry, true size, part names and numbers); find its faces by measuring and probing, since it has no names to pick by; and compare mass and topology before and after. Use when a model reads an imported STEP body (ImportStep) or the person brings a supplier's STEP part to change. Not for laying out an imported assembly (assembly-structure) or for an ordinary model that no longer builds (repair-a-model).
when: [step file, stp file, step model, step part, imported, imported body, imported part, imported model, imported step, import step, supplier model, supplier part, from a supplier, convert to editable, editable mt, iges, brep file, dumb solid, dumb body, no feature history, step body, solidworks, catia, from another cad]
says: [as step, from a supplier]
unless: [export the, export as, save as step, as a step file, save the part as]
tools: [draft.state, draft.measure, draft.insert, draft.set_input, draft.undo, part.probe, mt.describe_class, skill.read]
checks: [model.builds, part.shape, part.topology, geometry.mass.volume]
uses: [model-editing, part-modelling]
---
# Editing an imported model

An imported STEP part is exact geometry with no memory. It measures right and changes badly. Decide how you will change it before
the first feature: that choice costs more to undo than any feature.

## What the import kept, and what it lost

- **Kept**: the exact faces and edges, and the true size. `unit "file"` trusts the unit the file declares; a file that declares
  it wrongly comes in 25.4 or 1000 times off, so set `unit`. `upAxis y` turns a Y-up file. Also kept: the part names and numbers,
  and each instance's place in an assembly.
- **Lost**: the feature tree, sketches, parameters and their limits, and the design intent (what stays symmetric, which holes form
  a pattern). Also lost: face and feature names, most materials, tolerances and notes. Nothing in the body says why a size is what
  it is.

Say what was lost when it matters to the task. For example: "the wall is a face of the body, not a parameter, so making it thinner
means a cut or a rebuild."

## Decide: keep and add, convert, rebuild, or repair

1. **Keep the body and add features**: the usual answer. A hole, cut, pocket, boss or fillet goes after the import step and reads
   its solid. The body stays exact and traceable to the supplier's file, and your features carry parameters. This is right when
   the change is local and the rest of the part is someone else's design.
2. **Convert to editable MT**: right-click the part of an imported project and choose Convert to editable MT. It rebuilds the part
   as sketches and sheet or plate features beside the exact one, which stays. It suits sheet parts and plates. Read what it
   reports: "as sketches and slabs" means it fell back.
3. **Rebuild as MT features** by hand when the part will be changed again and again, its sizes must become parameters, or it is
   ours now. Measure the import, build it the way an engineer reads it (part-modelling), and compare until they agree. Keep the
   import beside it as the reference.
4. **Repair** only when the body itself is bad: not a solid, open shells, or a boolean that fails on it (repair-a-model). Never
   patch a good body.

Never edit the STEP file, and never replace a supplier's part without saying so. Say which route you took and why.

## Find faces without names

- **Measure first.** `part.probe` lists every round hole with its diameter, axis and where it runs, and says for a point whether
  it is in the material, empty, or on a face. `part.topology` counts faces, holes and cylinders, and `geometry.mass` gives the box.
- **Place features by those numbers.** Use a point on the face you measured, or coordinates. A click (`at`) snaps to the nearest
  face. Use a selector word (`top`, `bottom`, `normal:+z`) only when it names exactly the face you mean. Write the measured
  numbers in a comment, so the next person knows where a position came from.
- **A face you cannot reach** by a point or a word is a sign to rebuild that region rather than guess.

The worked rebuild, a keep-and-add example and the import's own classes are in `skill_read editing-imported-models` with
`reference=examples`.

## Mistakes seen

- Rebuilding a whole supplier part to add one hole.
- A hole placed by a guessed point that snapped to the wrong face.
- An import in inches read as millimetres: a part 25.4 times too small.
- Renaming or replacing the import step, so every assembly that places it breaks.

## Check before you finish

Write the "before" from the import: volume, box, bodies, and holes (`part.probe`). Then check, with `draft_measure` in a run or
`measure` in the Chat (a person reruns them with `/check <id>`):
- `model.builds` with no warnings, and `part.shape` shows one body unless the file has several.
- `geometry.mass`: the volume changed by exactly what you added or removed, worked by hand.
- `part.topology` and `part.probe`: the new holes and faces are where they should be, and the old ones are untouched.
- The import step keeps its name. A rebuild matches the import's volume within 0.1 %, with the same holes.

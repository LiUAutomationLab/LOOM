---
name: repair-a-model
description: Get a model that does not build working again by its cause - read the build error and the Problems, find the first failing step, name the cause (a lost reference, an open or unsolved sketch, a unit, a selector or pick that no longer finds its face, a value out of range), fix the cause rather than the symptom, rebuild, and compare mass and size with before. Use when a model does not build, a step is not built, build warnings appear, or an edit broke the model. Not for changing a model that builds (model-editing) or drawing a sketch that does not solve yet (sketching).
when: [no longer builds, not built, will not rebuild, does not rebuild, fails to rebuild, rebuild error, build error, build errors, sketch error, broken model, model is broken, repair, repair the model, lost reference, missing reference, broken reference, broke the model, problems panel, shows an error, gives an error]
says: [does not build, not build any more, will not build, stopped building, is broken, build error]
tools: [draft.state, draft.measure, draft.apply, draft.set_input, draft.set_parameter, draft.undo, mt.describe_class, sketch.solve, skill.read]
checks: [model.builds, sketch.validity, geometry.mass.volume, part.shape]
uses: [model-editing, sketching]
---
# Repairing a model that does not build

A repair is right when the model builds again AND is the same design it was. Most bad repairs make the error go away by removing
what failed: the model then builds and is wrong.

## The method

1. **Read every message.** `draft_measure model.builds` (a run) or `measure model.builds` (the Chat); a person sees the same in the
   Problems panel and with `/check model.builds`. Lines like "Not built because X failed: Y" are consequences: the cause is in X.
   Start with the FIRST step that failed in build order.
2. **Know what it should be.** The mass, volume and size it had: the task, the Brief, the saved file before an edit (`/diff` shows what
   the edit changed; a run's script is in `draft_state`), a checkpoint. Write them down: they are the "before".
3. **Name the cause.** The message names a statement; the cause is often next to it. The usual ones:
   - **Lost reference**: a step reads `sketch1.profile` and `sketch1` was renamed or deleted. Point it at the right module
     (`module.edit`) or rename back (`module.rename`); never delete the reader.
   - **Open or unsolved sketch**: `sketch.validity` shows open profiles or unsolved sketches. A line left out, two points meant to be
     one, a relation that repeats another (skill sketching, `reference=recovery`).
   - **Unit**: a bare number in a sketch is metres (`1` is 1 m, not 1 mm); a fillet "does not fit", a part a thousand times too big.
   - **Lost pick or selector**: a fillet, hole or flange placed by a point or a selector that no longer meets its face after a size
     changed. Tie the point to the parameter that moved the face.
   - **Out of range**: a value outside a parameter's domain or a class input's range (`mt_describe_class`).
4. **Fix the cause, in place, smallest change first**: one value, one statement, one binding. Not: suppressing or deleting the failing
   step, a boolean or a second sketch over it, a widened domain, a typed number where a parameter was.
5. **One cause at a time.** Rebuild after each fix: the next error may only show once the first is gone.
6. **Compare with before.** It builds with no warnings, the same bodies and holes (`part.shape`), and the volume and size within 0.5 %
   of before (or as the task changed them). A difference means the repair changed the design: find out why.
7. **Say what was wrong and what you did**: the cause in one line, the fix, before and after numbers.

## Mistakes seen in repairs

- Fixing the step the message names when the cause is a neighbour (a fillet that "does not fit" because the other fillet's radius
  has no unit).
- Deleting a feature to make the build pass; replacing a sketch with a box of the right size.
- Stopping at "it builds" without comparing the mass and size.

## Check before you finish

Run each with `draft_measure` (a run) or `measure` (the Chat); a person reruns them with `/check <id>`.
- `model.builds`: builds, 0 warnings. `sketch.validity`: no open or unsolved sketch.
- `geometry.mass` and `part.shape`: volume, size, bodies and holes as before the break.

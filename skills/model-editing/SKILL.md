---
name: model-editing
description: Change a model that already exists without breaking it: read it first, change the value that drives the shape rather than patching the result, keep the names other files hold, and check before and after. Use when the task changes an existing model or part: thinner, thicker, wider, longer, move or resize a hole, add, remove or replace a feature, change a material, or fix what a check found. Not for a new part from nothing (part-modelling) and not for edges alone (solid-fillet-edges leads, this skill follows).
when: [thinner, thicker, wider, narrower, longer, shorter, taller, enlarge, resize, make it smaller, make it bigger, existing model, existing part, edit the model, change the model, modify the part, move the hole, move the holes, holes apart, change the hole, remove the, delete the, replace the, save mass, save weight, lighter, change the material, fix the model, add another, another hole, instead, opposite end, other side, mirror the hole]
says: [change the hole from]
tools: [draft.state, draft.try_parameter, draft.try_input, draft.set_parameter, draft.set_input, draft.apply, draft.insert, draft.undo, draft.measure, draft.verify, mt.describe_class, skill.read]
checks: [model.builds, geometry.mass.volume, model.tree_style, assembly.mates]
uses: [part-modelling]
---
# Changing a model that already exists

An edit is judged by what it leaves behind. The task is done when the model does the new thing AND everything that worked still works:
it builds, its requirements pass, the files and mates that read it still find what they read, and its tree is no harder to change next
time. Most bad edits get the new size right and break one of those.

## The method

1. **Read before you change.** `draft_state` lists the modules, their inputs and the parameters. Find what decides the thing the task
   names: a parameter (`thickness`), a value in a sketch's `dimensions` list, an input on a feature (`hole.diameter`). Measure the
   model now (`draft_measure geometry.mass`) and write down the volume and size: the "before" you will compare with.
2. **Work out what the change should do**, in numbers, before making it: 2 mm thinner on an 80 x 50 plate is 8000 mm3 less; holes moved
   apart change no volume but move both hole centres.
3. **Change the driver, not the result.** Set the parameter or the sketch dimension that decides the size; everything that reads it
   follows (the hole that starts on the top face, the mirror of a hole, a mate onto a frame on that face). Never patch on top: a cut to
   make a plate thinner, a scale step, a second hole beside the first, a translate to move a feature. Those leave the old decision in
   place and a fix the next person has to find.
4. **The smallest move that does it, in this order**: one parameter (`draft_set_parameter`) > one input (`draft_set_input`) > a
   statement in a sketch > a new feature (`draft_insert`) > restructuring. Try a value first (`draft_try_parameter`,
   `draft_try_input`): keep it only when it helps the task and breaks no requirement that passed.
5. **A number typed where a parameter belongs**: when the task changes a size that is written into a step (and will likely change
   again), make it a parameter (`parameter.add`) and bind the step to it (`module.edit` to `inputs.name`), then change the parameter.
6. **Adding a feature**: where an engineer would add it in the tree, after the feature it sits on and before the fillets; a corner seen
   in the plan goes in the sketch (fillet statements), an edge made by the extrude takes a fillet step (skill solid-fillet-edges). New
   features follow part-modelling: sketch it, name it, mirror or pattern repeats.
7. **Removing a feature**: a feature in the middle of the tree (a cut, a hole, a fillet the next step works on) goes on its own with
   `module.delete` and `bridge: true`, as in a CAD tree: the next feature then works on the solid it worked on (`module.delete_plan`
   says first whether that is possible and why not). When it is not (a later step reads a face or sketch it made), `module.suppress` it
   and build: the warnings name what read it. Point those at the feature before it (`module.edit`), then `module.delete`. Never delete
   modules to make a measurement pass.
   Add `absorbed: true` to delete what only that feature used too (its sketch, a union's tool body; `module.delete_plan` lists them).
8. **Keep the names others hold.** Module names, outputs (`output Solid solid`, `output Point lip`), parameter names and JointOrigin
   frame names are read by assemblies, mates, drawings and other files. Keep them; rename only when asked, with `module.rename` (it
   updates the references), never delete-and-insert.
9. **Check before and after**: it builds with no new warnings; the volume moved by the amount you worked out; `model.tree_style` has
   no more issues than before; every requirement that passed still passes; for a part in an assembly, `assembly.mates` still 0 issues
   and the mated parts still sit where they did (or moved with the face, as meant).
10. **Say what changed**: each value old -> new, what else moved with it, what you checked. A person reviews the draft.

## The project's rules: Brief, hooks, memory, plan

- **The Brief**: the requirements in the opening message are the project's; every must that passed still passes (`draft_verify`
  runs them all; a person sees them with `/check brief`). A requirement the task breaks: stop and say so, never change it.
- **Hooks**: a project hook may check a change when it is applied (`before_apply`): a warning is shown with the change, a block
  stops it and names the check that failed. Fix the model so the check passes; do not route round it.
- **Project memory**: facts in the opening message (units, materials, names, suppliers) are decisions already made: follow them.
- **Plan first**: when a person approved your plan, follow it in order and say where you had to depart from it.
- **`change only: seat` in the message**: only that part may change, and a step that touches another is refused. Write the value on the
  part's own step instead of a parameter others read; if that cannot do it, stop and say which part must change too and why.
- A narrow side question (which step makes this face, what it weighs now): ask the helper sub-agent (`agent_delegate` in a run,
  `ask_helper` in the Chat) rather than guessing.

## The traps

- **Picks left behind**: a fillet, a hole or a flange placed by a point on a face (`at`) misses when the face moves; a point that read
  the parameter (`holeAt.z = inputs.thickness`) moves with it, a typed point does not. After changing a size, look for warnings that
  an edge or face was not found.
- **Symmetry broken by hand**: one of a mirrored pair moved on its own. Change the source feature or the spacing parameter; the mirror
  or pattern follows.
- **A count changed by copying**: a fifth hole added as a new step beside a pattern of four. Change the pattern's `count`.
- **A value outside its domain**: a parameter's `domain [min, max]` refuses it. Widen the domain only when the task asks for that size;
  the domain is a design limit someone set.
- **Protected values**: a value a person protected (the draft refuses it) stays; say the task needs it.
- **An edit on a copy**: change the part's own file, not a copy of it inside the assembly; every assembly that uses it follows.

## Worked example

`examples/plate_before.mt` -> `examples/plate_after.mt`: "Make the plate 2 mm thinner, put the holes 60 mm apart and round its corners
to 5 mm." Three changes, each where the value is decided: `thickness` 10 -> 8 mm and `holeSpacing` 50 -> 60 mm are parameter changes
(the hole point reads the thickness, the mirror follows the spacing); the corners are a `cornerRadius` parameter and four fillet
statements in the plate's sketch, not a fillet step. Every name and the output stay. Volume 39434.5 -> 31375.9 mm3, down 8058.6 as
worked out by hand.

## Check before you finish

Run each with `draft_measure` (the same tool is `measure` in the Chat; either name works); a person can compare with `/diff` and rerun with `/check`.

- `model.builds`: no warning the model did not have before.
- `geometry.mass`: the volume changed by what you worked out (or not at all, for a move).
- `model.tree_style`: no more issues than before the edit.
- The requirements in the opening message: everything that passed still passes.
- In an assembly: `assembly.mates` 0 issues, and `geometry.interference` no new overlaps.

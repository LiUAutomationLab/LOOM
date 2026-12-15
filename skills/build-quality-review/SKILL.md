---
name: build-quality-review
description: Review how a model is built, not what it is - change every driving size a little and see whether it still builds, read the steps for typed numbers, left-overs, hand-made copies, blocks joined or cut and names that say nothing, judge which findings matter, and mend the worst without changing the part. Use when a build is finished, before a model is handed to someone else, when asked whether a model is well built, robust, clean or easy to change, or to tidy one up. Not for a model that does not build (repair-a-model), for whether the part is the right one (check-against-description) or whether it can be made (manufacturability-review).
when: [build quality, quality review, well built, robust model, clean up the model, tidy the model, tidy feature tree, easy to change, easy to edit, survives a change, breaks when changed, model hygiene, review the modelling, unused steps, fragile model]
says: [well built, easy to change, hand it over, hand over the model, how it is built]
unless: [will not build, does not build]
tools: [draft.state, draft.measure, draft.flex, draft.apply, draft.set_input, draft.undo, mt.describe_class, skill.read]
checks: [model.quality, model.builds, geometry.mass.volume]
uses: [model-editing, design-intent]
---
# Reviewing how a model is built

A model can be the right part and still be a bad model: it falls over when someone changes the length. The review finds that now, while
the person who built it still knows why each step is there.

## The method

1. **Write down what it is**: volume, size, bodies and holes (`draft_measure geometry.mass`, `part.shape`). The review must not change them.
2. **Run the check**: `draft_measure model.quality`. It moves every driving size 10 % either way on a copy and reads the steps. It
   gives a score and the faults, worst first, each with its steps. A large model takes a while: each size is a rebuild. Read
   `sizes_not_tried`: a size nobody tried is not a size that holds. Try the important ones with `draft_flex`.
3. **Judge each finding** before you touch anything. The check sees numbers; you know what they mean:
   - Two equal numbers are one size only if they must stay equal. A 20 mm hole position beside a 20 mm plate is chance: leave it.
   - A shape that changes on purpose (a slot that opens, a count) is not a fault. Say it is meant.
   - A size that runs out of room has a limit: give the parameter that range, or tie the size in its way to it.
4. **Mend the worst first, one at a time**, rebuild, and compare with step 1:
   - *Breaks, loses a hole or leaves something behind when a size changes*: it stands at a typed number. Write it from the parameter: half the length,
     the top of the plate, a set distance from the edge.
   - *Blocks joined or cut*: one sketch of the outline and one extrude; holes as hole features.
   - *Made by hand several times*: make one, then mirror or pattern it.
   - *A step nothing uses*: remove it. Check first that it is not there for the person (a plane they made to work on).
   - *Steps named by number*: name them after what they make.
5. **Run it again.** Better score, same volume and size. If a mend changed the part, undo it.
6. **Report a short card**: the score before and after, what you mended, what is left and why you left it.

## Worked example

`examples/rail_before.mt` and `examples/rail_after.mt` are the same rail. Before, the second hole stands at a typed 75 mm and the plane
`plane2` is used by nothing. Make it 10 % shorter and the hole is 6 mm from its end while the other is still 15: the check says something
stays behind when `length` changes. After, each hole is placed from the length, the steps have names, and the volume is the same to the last digit.

## Mistakes to avoid

- Chasing 100: three small findings you can explain beat a rewrite that changes the part.
- Making every number a parameter. Two to eight that matter; the rest follow from them or stay typed.
- Renaming steps that other files or a drawing refer to.
- Mending what was there before you, when you were asked for something else: report it instead.

## Check before you finish

- `model.quality`: no serious fault; the rest explained. `sizes_not_tried` said out loud.
- `model.builds` without warnings, `geometry.mass` and the size as in step 1.

---
name: configurations-and-variants
description: Decide how to make more than one version of a design - a configuration (rows of one file that share its features, set by parameters, suppression and material), a variant (alternatives explored side by side to choose one, /variant and Review > What if > Gallery), a library part (a reusable class others place with their own inputs) or a new file (designs that will diverge) - then drive the versions from named parameters, work the dependent sizes from them, flex them across the rows, and keep parameter and feature names stable so every row and comparison still applies. Use when a part is needed in several sizes, lengths, materials or options, as a family or design table, or when two or three alternatives are to be compared. Not for a single change to one model (model-editing) or placing parts in an assembly (assembly-structure).
when: [configuration, configurations, configure, design table, variant, variants, family of parts, part family, product family, several sizes, several lengths, three lengths, two lengths, different lengths, different sizes, range of sizes, size range, left-hand, right-hand, left and right versions, alternatives, compare versions, save as configuration, two versions, three versions, several versions, small medium large]
says: [three widths, two widths, in two sizes, three sizes, two sizes, side by side]
unless: [holes of different sizes]
tools: [draft.state, draft.set_parameter, draft.apply, draft.flex, draft.measure, mt.describe_class, skill.read]
checks: [model.builds, geometry.mass.volume, part.shape, model.parameter]
uses: [model-editing, working-with-the-designer]
---
# Configurations, variants, library parts and new files

More than one version of a design is a decision about what the versions share and how long they stay together. Get it wrong and
either a fix must be made in five files, or one file carries rows that are really different parts.

## 1. Choose the container

- **Configuration**: the versions are one design: the same features, sizes and options differ (lengths, a hole count, a material, a
  feature on or off), they are kept and released together, and a fix to one should reach all. Rows of the file's configuration table.
- **Variant**: two or three ways to meet the same need, compared to pick one (lighter, cheaper, another layout). Temporary: run them
  with `/variant <n> <task>` as proposals side by side (Agents > Proposals); versions that differ only in values compare in Review > What if >
  Gallery (pictures, volume, mass, the exact material added and removed). Keep the winner, drop the rest: it becomes the design.
  A request for alternatives is complete as asked: do not ask for a target, the current mass or what must stay. Measure the
  open model as the baseline, keep its interfaces (holes, mounting faces, material) unless told otherwise, say so in one line,
  and start the variants; each shows its own saving, so the person chooses from results, not from questions. No go-ahead
  question ("Shall I start?"): say what you start.
- **Library part**: used in many assemblies or projects, each placing it with its own inputs (a standard bracket, a spacer): a class
  in the User Library (`module.extract` from the features), sizes as its inputs.
- **New file**: the versions will diverge (different features, owners, release dates), or a table would mostly be suppressed features:
  that is two parts pretending to be one. Save a copy and let them part.

If the person's words do not say which, assume by the rules above, say which and why in one line, and go on.

## 2. Drive every row from parameters

1. Each value that differs between versions is a **parameter named for what it is** (`length`, `holeCount`, not `d3`). A row sets
   only those: values, suppressed features, materials and appearances. It cannot set a feature input directly.
2. **Work dependent sizes from the drivers**: holes "10 mm in from each end" are `length / 2 - holeInset`, not a number per row.
   The fewer values a row sets, the fewer ways a row can be wrong.
3. **Range**: each parameter's domain covers every row; a configuration rule (`length >= 4 * holeInset`) states what must hold, so a
   row that breaks it is refused.
4. **Flex before you save**: `draft_flex` (a run) or `flex_check` (the Chat) on each driver, and build the extreme rows; a person runs
   What if > Sweep over the range (or `studio_variants`). A row that does not build is not a
   configuration.
5. **Save the table**: in a run, `draft_apply` with `parameters.save` and rows such as `{name: "L80", values: {length: "80 mm"}}`;
   a person uses What if > Configure; Apply makes a row current in one undoable step.
6. **Name rows by what differs** (`L80`, `Steel 3 mm`), and give each stocked version a part number: a String
   parameter per row, fed to the part's property. Numbers not given are placeholders to fill, not a question.

## 3. Keep names stable

Rows, rules, the Gallery and variant comparisons find parameters and features by name: choose names before the first row. Renaming afterwards breaks every row that uses it ("sets X, which the model no longer has"): rename with `module.rename` and
rewrite the rows in the same change. A variant keeps the original's names, so the comparison and a later merge line up step by step.

## Mistakes seen

- One file per length, edited by hand.
- A row that types a hole position the length should have moved.
- A configuration table of mostly suppressed features: two different parts.
- Building alternatives one after another in one file, losing the first.
- Questions (target, baseline, fixed faces) before any variant: measure and assume instead.

## Check before you finish

Run each with `draft_measure` (a run) or `measure` (the Chat); a person reruns them with `/check <id>`.
- `model.builds` and `geometry.mass` at the default and at the extreme rows; `part.shape` (bodies and holes the same in every row).
- `draft_flex` / `flex_check` holds for every driving parameter; `model.parameter` shows each driver with its unit.
- Every row applies, and the names the rows use are still in the model.

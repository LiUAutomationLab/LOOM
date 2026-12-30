---
name: choose-a-check
description: Choose the analyses that fit the open part or assembly, run them and say what they found. Use when asked to analyse or check a model without being told which check, or for a check that may not fit it, such as interference on one part or a sheet check on a solid block. Not for a check of an assembly the person names (assembly-checks), nor for a review of how a part is made (manufacturability-review).
when: [run analysis, run analyses, analyse part, analyze part, analyse model, analyze model, analyse bracket, analyze bracket, suitable analysis, suggest checks, suggest analysis, sheet check, stress analysis, strength analysis]
says: [analyse this, analyze this, analyse it, analyze it, run an analysis, what should i check, which check, which checks, which analysis, which analyses, what analysis]
tools: [draft.measure, eval.list, draft.state, skill.read]
checks: [model.builds, model.fitting_checks]
---
# Choosing a check

1. **Ask the model first**: `draft_measure` (in the Chat: `measure`) with `model.fitting_checks`. It builds the model and names the checks that fit,
   each with why, and the ones that cannot run.
2. **Run only what fits**, at most three unless asked for all. Name the check the person asked for first when it is on the list.
3. **A check that does not fit**: do not run it and do not report 0 as good news. Say why in one line and offer one that does:
   "Interference needs two or more parts and this is one. I can check its thinnest wall."
4. **Report** each check in one line: what was measured, the value with its unit, and where. A result `not_applicable` or `failed` has no number.

| Open | Checks |
|---|---|
| assembly | `geometry.interference`, `assembly.holes`, `geometry.stability` |
| sheet metal | `sheet.manufacturability` |
| one solid | `geometry.wall`, `model.repair` |
| moulded or cast | also `surface.draft` |
| 3D printed | also `print.check` |
| tolerances in the code | also `tolerance.status` |

## A bent plate drawn as a solid

The list may say a part looks like a bent sheet. Ask: "This looks like 12 mm plate with 1 bend. Check it as sheet metal?" Only after a yes run
`sheet.manufacturability` with `args` `{"as_sheet": true}`. Never decide it yourself.

## Stress, frames and heat need numbers from the person

`structure.solid`, `structure.frame` and `thermal.steady` need what the shape cannot tell: which faces are held, the load with its size and
direction (or the heat), and a material. Ask for what is missing in one question. Never invent a load, a held face or a material, and never
run with a made-up one "to show how it looks".

`structure.solid` uses its solver `fitted` when you name none. If it cannot run, say why and ask before using `quick`: its peak stress at holes,
fillets and curved faces can be well off.

## Check before you finish

Every number you report came from a check you ran on the model as it is now, and nothing in the model was changed.

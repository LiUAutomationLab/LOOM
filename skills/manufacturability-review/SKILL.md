---
name: manufacturability-review
description: Review a part or assembly the way the shop that makes it would - DFM (tool access, walls, bends and draft, standard holes and stock sizes, tolerances no tighter than needed), DFA (fewer parts, each part justified, self-locating, no adjustments) and whether the material and process suit the quantity - run the Make checks, and report findings ranked by cost, each with a proposed change, without applying them. Use when asked to review a design for manufacture or assembly, to make a part cheaper or easier to make or assemble, or whether another process or material would suit. Not for modelling the part (the process skills machined-part, sheet-metal-part, moulded-part, weldment, turned-part) or checking it against what was asked (check-against-description).
when: [manufacturability, manufacturable, design for manufacture, design for manufacturing, design for assembly, dfm, dfa, review for manufacture, review for manufacturing, review for assembly, shop review, manufacturing review, cheaper to produce, cheaper to manufacture, easier to manufacture, easier to assemble, cost to produce, reduce part count, lower part count, fewer parts, which process, another process, other process, machined or cast, process choice, axis mill, machine shop, hard to machine, trouble making]
says: [can this part be made, can this be made, can it be made, be manufactured]
tools: [draft.state, draft.measure, part.probe, view.look, mt.describe_class, mt.find_class, skill.read]
checks: [sheet.manufacturability, sheet.bends, fabrication.cost, cost.material, weld.coverage, nesting.yield, fasteners.fit, part.shape, geometry.interference]
uses: [working-with-the-designer, model-editing]
---
# Reviewing a design for manufacture and assembly

A review is the list of things the shop would push back on, each with what it costs and the change that removes it, most expensive
first. You propose; the designer decides. Change nothing during a review unless the person asks.

## Before you look

1. **Know the job**: process, material, quantity, who makes it. Quantity decides most answers: 10 off is machined or fabricated from
   stock, 10,000 off is moulded, cast or stamped. If the quantity or process is not given and would change your advice, ask that one
   question (working-with-the-designer); otherwise assume the usual for the part and say so.
2. **Measure before you judge**: run the checks that apply (list below). A person sees them together in Make > Shop check. Every
   finding quotes a number from a check, a probe or the model, never a feeling.

## DFM: walk the part as the machine would

3. **Tool access**: count the setups (directions a tool comes from) and make each feature reachable from one of them (look
   with `view_look`; a person sees it in Analysis > Check > Accessibility). Inside corners of milled pockets need the cutter radius; deep
   narrow pockets, deep small holes and undercuts need special tools.
4. **Process rules**: the process skill holds the numbers (bend radius against thickness, flange length, holes clear of bends, even
   and drafted walls, weld access). Check each against the part; `skill_read manufacturability-review` with `reference=rules` has
   the rules of thumb by process, `reference=worked` a review written out.
   3D printing: `print.check` gives the overhangs, the support, the bed contact and a better side up.
5. **Standard before special**: holes at drill and clearance sizes from the hole table (not 6.37 mm), threads from the table, sheet
   and bar you can buy, one fastener size and one driver where possible. An odd size is a special tool or a special order.
6. **Tolerance only where it works**: a tight size on a free surface is cost with no benefit (skill tolerances-and-fits).
7. **Material**: suits the process (weldable, bendable, mouldable), the environment and the price; the same material across an
   assembly where nothing argues against it (`cost.material`).

## DFA: question every part

8. For each part ask: does it move relative to its neighbours, must it be another material, must it come apart for assembly or
   service? If all three are no, it is a candidate to merge into a neighbour.
9. **Fasteners**: fewer, one size, reached from one side; at volume, tabs, snaps or a weld replace loose screws.
10. **Self-locating**: a tab, dowel, shoulder or pilot places each part, so no fixture and no adjustment; symmetric, or clearly
    asymmetric so it cannot go in the wrong way; parts added from one direction, the base part first.

## Another process or material

11. Suggest it only with a reason in numbers: a frame of twelve welded pieces that one bent sheet could replace; a machined block
    needed 5,000 times; a casting needed twice. Say what the switch changes in the shape (draft, even walls, bend reliefs) and in the
    cost (tooling against unit price), and that it is a redesign, not a setting.

## Report

One line per finding: **where** (feature or part name), **what** (the rule and the measured value), **why it costs**, **the change**,
and **how much it matters** (high, medium, low). Highest first, then what passed. Offer one next step as a statement, not a question
("I can build findings 1 and 2 as a proposal", or `/variant` to compare fabrication.cost with the original). Never apply a finding on
your own.

## Mistakes seen in reviews

- Advice with no feature and no number ("consider simplifying the part").
- A process switch for the wrong quantity (an injection mould for five parts).
- Changing the model during the review, or rewriting the whole part when one feature was the problem.
- Reviewing from the picture without running the checks.

## Check before you finish

Run each with `draft_measure` (a run) or `measure` (the Chat); a person reruns them with `/check <id>` or Make > Shop check.
- Sheet: `sheet.manufacturability`, `sheet.bends`, `nesting.yield`. Weldment: `weld.coverage`. Screws: `fasteners.fit`.
- Every part: `fabrication.cost` or `cost.material`, `part.shape` (holes, size), `geometry.interference` for an assembly.
- Is every finding tied to a feature and a number, and was nothing applied?

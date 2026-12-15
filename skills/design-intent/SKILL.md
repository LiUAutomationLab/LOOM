---
name: design-intent
description: Before modelling a part: state its function, interfaces, how it is made, its datums and driving parameters, and a feature plan in plain words. Use at the start of anything new, before the first sketch, above all when the request is one short line ("build me a simple chair") that does not say what the thing does, what it connects to, how it is made or which sizes someone will want to change.
when: [design intent, plan the part, design a part, how it is made, function interfaces datums, feature plan, plan the features]
says: [before you model, before modelling, what the part does, connects to, bolt to, bolts to, mount to, mounts to, build me, build us, build a, build an, create me, make me a, make me an, make a, make an, create a, create an, model me, design me, design a, design an, i want a]
unless: [a drawing, an assembly drawing, a section view, a report, skill, plugin, an exploded view, make a list, make a hole, make a cut, make a copy, make a sketch, create a sketch, a new version, a new revision]
tools: [mt.describe_class, mt.find_class, doc.lookup, skill.read]
checks: [model.tree_style]
---
# Design intent: decide what the part is before drawing it

An engineer does not start with a sketch. They start with what the part must do and how it will be made, and the tree follows from
that. Write the answers as an INTENT comment at the top of the file and a one-line `about` summary, before any module.

## The intent block: six lines

    // INTENT
    //   Function:   what it does and what load or job it carries.
    //   Interfaces: what touches it, bolts to it, fits in it (sizes of bores, screws, mating faces).
    //   Process:    how it is made; if the task does not say, the usual choice, marked "(assumed)".
    //   Datums:     where the origin is and which planes the part is symmetric about.
    //   Parameters: the few numbers that drive it (they go in the parameters section).
    //   Plan:       the features in order, in plain words: 1 base outline -> 2 extrude -> 3 hole -> 4 mirror ...

Keep it short. If a line has nothing to say, write "none". The plan is what the tree must look like: one step per feature.

## Process decides how to model

| Process | Model it as | Not as |
|---|---|---|
| Machined from plate or block | the part's outline sketched and extruded, then pockets, holes, fillets; or a stock Box minus cuts | unions of boxes to make an outline |
| Turned (lathe) | the half section sketched and revolved; grooves and bores in the section | stacked cylinders |
| Sheet metal | base flange, edge flanges, bends, flat pattern (sheet-metal tools) | a shelled box |
| Weldment | each member as its own body (plate, tube, bent bar), joined at the end | one body carved from primitives |
| Cast or moulded | outline + bosses + ribs, draft on walls, fillets everywhere | sharp machined corners |
| 3D printed | like moulded, without draft; holes for heat-set inserts | |

## The Brief, the plan and project memory

- The project's Brief requirements (in the opening message) are interfaces and limits: write them into the INTENT lines they
  belong to (a mass limit under Parameters, a bore size under Interfaces). A person adds one with `/goal <sentence>`.
- With plan first, the plan a person approves is the INTENT `Plan` line written out as numbered steps, each with its sizes and the
  check that proves it.
- Project memory facts (materials, the process the shop uses, naming) answer Process and Interfaces before you assume.

## When to ask and when to assume

- Assume, and say so: material, process for a simple part, a missing fillet radius, where the origin goes.
- Ask (in the Chat, before building) only when the answer changes the whole tree: sheet metal or machined, one part or a weldment,
  a size the task does not give and nothing implies.
- In an agent or benchmark run there is nobody to ask: assume, mark "(assumed)" in the INTENT block, and go on.

## Datums and symmetry

Put the origin on the part's symmetry planes or its main axis. Then one feature plus MirrorFeature (or a pattern) makes the rest, the
numbers are half-sizes, and changing a parameter keeps the part symmetric. A part with no symmetry gets its origin on the face it
mounts by.

## Driving parameters

Two to eight numbers: overall sizes, thickness, hole spacing, the sizes an interface fixes. Everything else is derived from them
(`inputs.spacing / 2`) or a fixed choice. A number that a user would change goes in `parameters`; a number nobody would change
stays in the step.

## Worked example

`examples/motor_mount.mt`: a NEMA 17 motor plate. The INTENT block at its top gives the function, the 22 mm pilot and 31 mm screw
square as interfaces, the process (assumed: machined plate), the datum at the bore centre, four parameters and a four-step plan; the
tree is exactly that plan (the screw centres are sketch points, the holes one IsoHoleSeries). Volume 19101.3 mm3.

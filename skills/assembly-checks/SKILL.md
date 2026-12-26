---
name: assembly-checks
description: Check an assembly the way an engineer does: how it is held, overlaps, loose parts, flush faces, fastener fit, missing welds, mass and tipping, motion. Fix the model, not the check. Use when an assembly is built and must be shown sound before it is called done, or when parts collide, float, tip over or a check fails. Not for checking one part against its description (check-against-description).
when: [check the assembly, assembly checks, assembly review, interference, interfere, collide, parts collide, collision, clash, parts overlap, every part connected, part connected, floating part, touches nothing, held together, flush faces, flicker, fastener fit, missing weld, weld coverage, centre of mass, center of mass, tip over, sweep clear, overlap, overlaps]
says: [in the assembly overlap]
tools: [eval.list, draft.measure, draft.verify, draft.state, draft.insert, draft.set_input, mt.describe_class, project.rules, view.look, skill.read]
checks: [model.builds, assembly.mates, assembly.connected, geometry.interference, faces.coplanar]
kinds: [assembly]
uses: [assembly-mating, check-by-looking]
---
# Checking an assembly

An assembly can build, show every part and still be wrong: a part that floats a millimetre above its seat, two parts that share
volume, a screw with no hole, a frame joint with no weld, a stand that tips. Each check below answers one question an engineer asks
when reviewing an assembly. Run them in this order, cheap ones first, and fix what each finds in the MODEL (the mate, the frame,
the part) before the next. Never "fix" a finding by changing the check's arguments until it passes.

## Cheap and text only, or built: run the cheap ones first

| Check | Builds the model? | About |
|---|---|---|
| `assembly.mates` | no: reads the text | 1 s |
| `model.builds` | yes | a few s |
| `geometry.interference`, `assembly.connected`, `faces.coplanar`, `assembly.holes` | yes (one build, shared) | 1-20 s |
| `fasteners.fit`, `weld.coverage` | yes | 5-20 s |
| `geometry.mass`, `geometry.stability`, `motion.tip_margin` | yes | a few s |
| `motion.joint_reach`, `motion.sweep_clear` | rebuild once per frame | 10-90 s |
| `motion.stands`, `motion.joint_load` | MuJoCo simulation | 5 s and up |

Run a check with `draft.measure` (`evaluator` = the id, `args` = its arguments); `eval.list` lists them with their cost. The checks
on one draft share one build, so after `model.builds` the geometric ones are quick. A result with status `not_applicable` says why
(no fasteners, no weldment members, no driven joint): that is not a pass and not a fail, and its note names what is missing.

## The order, and what each check answers

In order: `assembly.mates` (how it is held: a base, every part mated, in context, in hole or on layout, mates onto frames the parts give), `assembly.connected` (parts that touch nothing, or hang on one neighbour), `geometry.interference` (parts that overlap), `faces.coplanar` (flush faces that flicker), `assembly.holes` (holes of neighbouring parts on one line), `fasteners.fit` (fasteners that fit their holes and threads), `weld.coverage` (joints missing a weld), `geometry.mass` and `geometry.stability` (mass, centre of mass, whether it stands), `watch.values` (limits the user set by hand: none may leave its range), and for a mechanism `motion.sweep_clear` and `motion.joint_reach`. What each failing result looks like, what it means and the change to make in the model is in the reference file checks (`skill_read assembly-checks` with `reference=checks`).

## The faults, and the change to make in the model

| What the check says | What it usually means | Change in the model |
|---|---|---|
| assembly.mates `placed` / `typed target` | the part is put in place by coordinates | a JointOrigin on the parent + OriginJoint (skill assembly-mating) |
| assembly.mates "fewer than two parts" | the parts are plain solids, not components | a `Geometry.Assembly.Component` per part, or a file per part |
| interference: a thin slab | a seat frame off by a thickness, wrong `flip` or offset sign | move the parent's frame (from the same parameter as the face) |
| interference: part inside part | drawn in place AND mated, or wrong frame | draw the part at its own origin; mate the frame that touches |
| connected: floating part | an offset or frame leaves a gap | put the frame on the face the part sits on; offset 0 |
| connected: dangling where it should sit on two | it reaches only one support | size or place it from the parameters of both supports |
| coplanar pair | a part drawn twice, or a thin part inside a face | remove the copy; set the thin part on the face, not in it |
| holes: 0.5 mm off, "move the second part's hole by (...)" | the two parts place their holes from different numbers | one parameter or one frame for both holes; not a nudge of one number |
| fasteners: overlaps, no clearance hole | screw placed without a hole | a hole feature at the screw; FastenerInHole |
| weld: unwelded joint | members touch, no bead | `weld a to b size 4 mm;` between two parts, WeldAtContact between bodies of one part (or say it is bolted) |
| stability: tips, low tip angle | centre of mass high or outside the footprint | wider base, heavier parts lower |
| sweep: new overlap at a value | parts collide while moving | move the axis, add clearance, or stop the joint before it |

## Worked example

`examples/gusset_bracket.mt`: a base plate (100 x 60 x 10 mm with two bolt holes, grounded), an upright wall (80 x 10 x 60 mm) and
a triangular gusset (30 mm legs, 8 mm thick), each drawn at its own origin and wrapped in a Component. The plate gives two named
frames, `wallSeat` and `gussetSeat`, worked out from the same parameters (`wallFront`, `wallThickness`, `plateThickness`); the wall's
`foot` and the gusset's `corner` are mated onto them with OriginJoint. Volume 110029.2 mm3. Results:

- `assembly.mates`: mate_issues 0; parts 3 (1 fixed, 2 mated); mates 2 (named targets); base_parts 1.
- `geometry.interference`: interference_count 0. `assembly.connected`: 3 parts, 1 group, 0 floating, 0 dangling (each part touches
  the other two). `faces.coplanar`: 0. `geometry.mass`: volume 1.100e-4 m3, 3 parts without material (mass 0 until materials are
  assigned). `geometry.stability`: upright, tip angle 45 deg. `fasteners.fit`, `weld.coverage`, `motion.sweep_clear`: not applicable.
- Broken on purpose (the gusset frame 5 mm into the wall, the wall mated with `offset = 3 mm`): interference finds
  `wall x gusset: 980 mm3, a box of 8 x 5 x 27 mm`; connected then reports the plate and the wall held by one neighbour only (the
  wall touches only the gusset it overlaps), and assembly.mates still passes: the mates are well formed, the frames are in the
  wrong place. That is why the text check comes first but never alone.

## Check before you finish

Run each with `draft_measure` (the same tool is `measure` in the Chat; either name works); a person can rerun any with `/check <id>`.

- `assembly.mates`: 0 issues (text only: run it after every mate you add).
- `model.builds` with 0 warnings; `geometry.interference` 0 (or only overlaps a person allowed).
- `assembly.connected`: 1 group, 0 floating; every dangling part is one that really hangs on one neighbour.
- `faces.coplanar` 0; `fasteners.fit` and `weld.coverage` 0 failures when the assembly has fasteners or weldment members.
- `geometry.mass` volume matches your estimate; for something that stands, `geometry.stability` upright; for something that moves,
  `motion.sweep_clear` clear over the joint's range.

---
name: fasteners-and-standard-parts
description: Join parts with ISO bolts, screws, washers and nuts: pick the fastener, size the clearance or tapped hole, one hole series and one fastener series on sketched points, check fasteners.fit. Use when parts are bolted or screwed together, or when bolts, screws, nuts, washers or tapped holes are asked for. Not for plain holes in a single part with no fastener in them (part-modelling or machined-part).
when: [fastener, fasteners, bolted joint, bolt together, bolted together, bolted to, nut, nuts, washer, washers, hex bolt, socket head screw, thread engagement, bolt length, screw length, standard hardware, hardware, socket head screws, bolts tapped holes, screws tapped holes, bolts and nuts]
says: [!for m# * bolt !hole !circle !pattern, !for m# * bolts !hole, !for m# * screw !hole !thread, !for m# * screws !hole, !for a bolt !hole !circle !pattern, !for a screw !hole !thread, add * * bolts !hole, add * * screws !hole, put * * bolts !hole, put * * screws !hole, fit * * bolts !hole, fit * * screws !hole, the bolts in, the screws in, cap screw, cap screws]
tools: [assembly.fasten, mt.describe_class, mt.find_class, sketch.solve, draft.insert, draft.verify, draft.measure, skill.read]
checks: [model.builds, geometry.mass.volume, model.tree_style, sketch.validity, fasteners.fit]
kinds: [assembly]
uses: [assembly-mating, part-modelling]
---
# Bolting and screwing parts together

An engineer picks a fastener from the standard (ISO 4017 hex bolt M6x30), makes the hole that standard asks for in each part, and
puts the catalogue part in the hole. The model holds the same three facts, so the parts list and `fasteners.fit` can read them.

## The method

1. **Pick the joint**: a through bolt + washers + nut (`part = "bolt"`, ISO 4017) when both sides can be reached; a socket head cap
   screw into a tapped hole (`part = "screw"`, ISO 4762) for one side only or a thick part. At least two fasteners; centres at
   least 1.5 d from an edge and 3 d apart.
2. **One sketch of the fastener centres**: `point` statements in one `Geometry.Sketches.Sketch`, then
   `Geometry.Sketches.SketchPoints` (`plane`). Every hole and every fastener uses these points, so they line up by construction.
3. **Holes as hole features on each part**: `Geometry.Hardware.IsoHoleSeries` (`solid`, `at = points.points`, `size` "M6",
   `kind` "simple", `fit` "normal" = 6.6 mm for M6) on each part the bolt passes through; blind tapped holes are
   `Geometry.Hardware.IsoTappedHoleSeries` (`size`, `depth`, `point = "118"`). The same `size` string in hole and fastener.
4. **Place the parts** (skill assembly-mating): each part at its own origin, a Component, the second part mated onto a JointOrigin
   on the first by an OriginJoint. Fasteners need no mate.
5. **Fasteners in the holes, one series per kind**: `Geometry.Hardware.IsoFastenerSeries` (`at`, `part` bolt / screw / washer /
   nut, `size`, `length`, direction `dz`), on the points lifted to the face where each starts with `Geometry.Points.MovePoints`
   (`points`, `dz`). A bolt's head bears on its point and the shank runs the way `dz` points; a washer or nut starts on its point.
   For one bolt through a stack: `Geometry.Hardware.IsoFastenerStack` (`axis`, `clamped`, `size`) makes bolt, washers and nut; `clamped` is the list of parts it goes through, so the nut follows when a plate changes.
6. **Length**: through bolt = grip + 2 washers + nut + one pitch, rounded UP to a standard length (6, 8, 10, 12, 16, 20, 25, 30,
   35, 40 ...). Screw = clamped part + engagement (1 d in steel, 1.5-2 d in aluminium), shorter than the tapped depth.
7. **Holes there already** (imported parts, or plates mated with their holes in line): `assembly_fasten(parts=["cover", "box"])` reads the
   holes and puts in the screws, washers and nuts with the right size and length, the part under the head first. Steps 2 and 5 are then not needed.

**Only the bolt is asked for** ("build me an M10 bolt"): no holes and no second part. Use the catalogue part, not a cylinder with a
hexagon on it: `Geometry.Hardware.IsoHexBolt` (`axis`, `size` "M10", `length`), or `IsoScrew` for a socket head. Its length is a
parameter, `detail = "modeled"` cuts the real thread, and a length you were not given is assumed and said.

Full detail (load and preload, every placing class, washer offsets, what not to do): `skill_read fasteners-and-standard-parts` with
`reference=method`; clearance, tap drill, head and nut sizes by thread: `reference=sizes`.

## Mistakes seen in runs

- The second plate drawn in place on an `OffsetPlane` (bolted-plates eval, 2026-12-08): fasteners fit, but `assembly.mates` finds
  1 issue. Draw it at its own origin and mate it.
- A bolt as a cylinder, or a hole cut with a cylinder: no standard, no parts-list line, `fasteners.fit` finds nothing to check.
- Fasteners copied one by one (bolt1, bolt2 ...): one series on the sketch points.
- An M5 hole for an M6 bolt, or a bolt too short to pass the nut by one pitch: `fasteners.fit` fails or warns.
- Fasteners unioned into a part: each fastener is its own body.

## Check before you finish

Run each with `draft_measure` (the same tool is `measure` in the Chat; either name works); a person can rerun it with `/check fasteners.fit`.
- `fasteners.fit`: 0 failures and 0 warnings (clearance, thread, engagement, tip past the nut, tip inside a blind thread).
- `assembly.mates`: 0 issues when there are two or more parts.
- `model.builds`: no warnings; each part, bolt, washer and nut its own body.
- `model.tree_style`: 0 issues (hole features, one series per kind). `geometry.mass`: parts minus holes plus fasteners.

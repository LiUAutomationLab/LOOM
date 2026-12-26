---
name: mechanisms
description: Make an assembly move like the real one: a grounded base, each moving part on the joint that leaves its motion, values as parameters with real stops, coupled motions, checked through the sweep. Use when parts must move in use: hinges, lids, drawers, sliders, linkages, cranks, gears, folds, or a motion study. Not for parts fixed together (assembly-mating) or a single part.
when: [mechanism, mechanisms, moving parts, hinged, hinged lid, lid opens, door swings, revolute joint, slider joint, sliding, slides out, slider crank, crank, four bar, linkage, drawer, ball joint, pin in slot, lead screw, gear train, rack and pinion, cam follower, joint stops, range of motion, folding, swivel, motion study, gears, hinge, hinges, swing open, rotate together, slider]
says: [turn together, move together, swing open, that opens, opens to]
unless: [hinge plate]
tools: [mt.describe_class, mt.find_class, sketch.solve, draft.insert, draft.verify, draft.measure, skill.read]
checks: [model.builds, geometry.mass.volume, assembly.mates, geometry.interference, motion.joint_reach, motion.sweep_clear]
kinds: [assembly]
uses: [assembly-mating, part-modelling]
---
# Making an assembly move

Right when driving its one value (lid angle, drawer travel) moves every part as the real one moves, stops where it stops, and
nothing passes through anything on the way. A lid fixed open by a rotate step has the right volume and is still wrong.

## The method

1. **Ground the base**: the part that stands still, a `Geometry.Assembly.Component` with `grounded = true`.
2. **Each part at its own origin**, as made (the lid flat at the origin), wrapped in a Component.
3. **Say each motion in words**, then the joint kind that leaves exactly it: a turn `revolute`, a slide `slider`, both
   `cylindrical`; a part that does not move in use is `rigid`.
4. **Frames from the parts**: a `Geometry.Joints.JointOrigin` on the parent at the joint (the hinge on the box's back top edge,
   `nx`/`ny`/`nz` along the hinge line) and one on the moving part at its pivot; one `Geometry.Joints.OriginJoint` with `kind`.
5. **The value is a parameter with the real stops**: `parameter Angle opening domain [0 deg,110 deg] default 30 deg;` and
   `lid.angle = inputs.opening; lid.angleMin = 0 deg; lid.angleMax = 110 deg;` (`offset`, `offsetMin`, `offsetMax` for a slide).
6. **Coupled motions**: `MotionLink`, `GearCoupling`, `RackPinion`, `CamFollower`; bind the follower's value to the link's output.
7. **Named positions**: `Geometry.Joints.JointPosition` (`name`, `values` such as `["opening = 110 deg"]`).
8. **No passing through**: a `Geometry.Joints.ContactSet` (`solids` the base first, then the moving parts).

Which joint leaves which motion: `skill_read mechanisms` with `reference=joints`. A slider-crank step by step:
`reference=slider-crank`. The method in full, the faults and the worked example in words: `reference=method`.

## Mistakes to avoid

- A moving part on a rigid joint plus a `RotateSolid` by a typed angle: no stops, nothing for `motion.*` to drive.
- No stops (-360..360 for a lid that stops at 110): a sweep drives it through the box.
- The axis typed in the assembly (`PointXYZ` numbers): the hinge stays put when the box changes.
- Nothing grounded: the whole assembly swings when one value changes.

## Check before you finish

Run each with `draft_measure` (the same tool is `measure` in the Chat; either name works); the motion checks are slow (10-90 s), so run them last.
- `model.builds` at the default and at both stops; the volume does not change with the value.
- `assembly.mates`: 0 issues. `geometry.interference`: 0 at the drawn pose.
- `motion.joint_reach`: each stop is reached and the part moves the right way (the lid up, not into the box).
- `motion.sweep_clear`: 0 new overlaps over the range.

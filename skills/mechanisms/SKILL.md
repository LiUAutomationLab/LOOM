---
name: mechanisms
description: Make an assembly move like the real one: a grounded base, each moving part on the joint that leaves its motion, values as parameters with real stops, coupled motions, checked through the sweep. Use when parts must move in use: hinges, lids, drawers, sliders, linkages, cranks, gears, folds, or a motion study.
when: [mechanism, mechanisms, moving parts, hinged, hinged lid, lid opens, opens to, door swings, revolute joint, slider joint, sliding, slider crank, crank, four bar, linkage, drawer, ball joint, pin in slot, lead screw, gear train, rack and pinion, cam follower, joint stops, range of motion, folding, swivel, motion study]
tools: [mt.describe_class, mt.find_class, sketch.solve, draft.insert, draft.verify, draft.measure, skill.read]
checks: [model.builds, geometry.mass.volume, assembly.mates, geometry.interference, motion.joint_reach, motion.sweep_clear]
uses: [assembly-mating, part-modelling]
---
# Mechanisms: parts that move the way the real ones do

A mechanism model is right when driving its one value (the lid angle, the drawer travel, the crank angle) moves every part the way the
real one moves, stops where the real one stops, and nothing passes through anything on the way. The volume says nothing about that:
a lid fixed open at 30 degrees with a rotate step has the right volume and is still wrong.

## The method

1. **Name the base and ground it**: the part that stands still (the box, the frame, the housing). It is drawn at the origin, named as a
   component with `grounded = true` (`Geometry.Assembly.Component`, as the worked example does), and is the parent of the first joints;
   `assembly.mates` reads it as the base. Only when the drawn base is itself moved by a joint (a chain built from the other end) put
   the assembly back with `Ground` (`solids` = all parts, `grounded` = the base as posed).
2. **Draw each part at its own origin**, as it is made, not where it ends up: the lid flat at the origin, the crank along X.
3. **Say each part's motion in words, then pick the joint that leaves exactly that** (table below): a turn, a slide, both, a slide
   over a plane, a turn about a point. A part that does not move in use gets a rigid joint, never a moving one with the value fixed.
4. **Frames come from the parts**: put a `JointOrigin` on the parent where the joint is (the hinge line on the box's back edge, the
   bore of a bracket) and one on the moving part at its own pivot, both named the same, then one `OriginJoint` with `kind`. The frames
   move with their parts, so when the box grows the hinge goes with it. A typed point frame (RevoluteJoint `toPoint`) is fine only
   when it is a point the parent gives (an output such as `glass.lip`), not numbers typed in the assembly.
5. **The motion's value is a configuration parameter with real stops**: `parameter Angle opening domain [0 deg,110 deg] default 30 deg;`
   then `joint.angle = inputs.opening; joint.angleMin = 0 deg; joint.angleMax = 110 deg;` (`offset`, `offsetMin`, `offsetMax` for a
   slide). The stops are the real ones: where the lid hits its stay, where the drawer hits its runner end. A value outside them is an
   error naming the limit, so a drive or a sweep stops there as the real thing does.
6. **Tie the motions that move together** (one value drives the mechanism): `MotionLink` (follower angle or length = ratio x driver +
   offset, `perRadian` ties a length to an angle), `GearCoupling` (gear pair or belt, by ratio or pitch radii), `RackPinion` (slide =
   radius x angle), `CamFollower` (the follower keeps touching the cam). Bind the follower joint's value to the link's output.
7. **Name the positions people talk about**: `JointPosition` with `name` and `values` (`["opening = 0 deg"]` Closed, `["opening = 110 deg"]`
   Open; a folding scooter's Ride and Folded).
8. **Keep parts out of each other**: a `ContactSet` with the base as `solid` and the moving parts as `solids` errors on every build where
   two overlap (touching is fine), and its `solid` output is used downstream so it is always built.
9. **Check the motion**, not only the pose: `motion.joint_reach` (the joint gets to a target and the part really moves that far),
   `motion.sweep_clear` (through the whole range, no new overlaps), `geometry.interference` (at the drawn pose), and for something that
   stands or carries load `motion.tip_margin`, `motion.stands`, `motion.joint_load` (torque to move and hold).

## Which joint leaves which motion

Every joint states the motion it leaves (`mt.describe_class` shows `leaves:`): RigidJoint none, RevoluteJoint a turn, SliderJoint a slide, CylindricalJoint both, PlanarJoint a slide in a plane and a turn, BallJoint a tilt and a spin, PinSlotJoint a turn and a slide in a slot, ScrewJoint a turn that advances, AsBuiltJoint or RotateJoint a motion in place; OriginJoint takes any of them as its kind. The full table, with each joint's value and stops, is in the reference file joints (`skill_read mechanisms` with `reference=joints`).

## A slider-crank, in words

A slider-crank built step by step (crank, rod, slider, the coupling between them) is in the reference file slider-crank (`skill_read mechanisms` with `reference=slider-crank`).

## The faults

- **A moving part on a rigid joint plus a rotate step** (a `Rotate` by a typed angle): it looks right at one
  angle, but no stop holds, `motion.*` cannot drive it, and Drive joints shows no slider. Use the joint that leaves the motion.
- **No stops**: an angle left at -360..360 for a lid that stops at 110: a sweep drives it through the box. Give the real limits, and
  the configuration parameter the same domain.
- **The axis typed in the assembly** (`toPoint` from `PointXYZ(0, 120 mm, 60 mm)` and `toNx = 1` written there): the hinge stays put
  when the box changes. Put a `JointOrigin` on the parent (its position from the parent's own parameters) and use `OriginJoint`.
- **Nothing grounded**: every part on a joint to another moving part, or the base moved by a joint, with no `Ground`: the whole
  assembly swings when one value changes.
- **Parts that pass through each other through the range**: no `ContactSet` and no `motion.sweep_clear`; the pose as drawn is clear,
  the lid at 110 deg is inside the wall.

## Worked example

`examples/hinged_lid.mt`: a 200 x 120 x 60 box (one rectangle extruded, shelled 3 mm open at the top) is the base, drawn at the origin.
It gives the hinge as a `JointOrigin` named `hinge` on its back top edge, axis -X so a positive angle lifts the lid. The lid, a
200 x 120 x 5 plate drawn at its own origin, has its own `hinge` frame on its back bottom edge. One `OriginJoint kind revolute` joins
them; `opening` (default 30 deg) drives it with stops 0..110 deg. JointPositions Closed and Open, and a ContactSet of box and lid.
Volume 200*120*60 - 194*114*57 + 200*120*5 = 299388 mm3 at every angle: a joint moves a part, it never changes it. At 0 deg the lid
lies on the rim (z 60..65 mm); at 110 deg it rests back behind the box (y 120..166 mm); `opening = 130 deg` is the error
"The joint angle 130 deg is outside its limits 0 to 110 deg", and widening the stop to drive the lid to -10 deg makes the ContactSet
report the lid running into the box.

## Checks before finishing

- It builds with no warnings at the default value and at both stops (`model.builds`), and the volume does not change with the value.
- `motion.joint_reach` reaches each stop, and the part moves the way it should (the lid up, not down into the box).
- `motion.sweep_clear` over the range: 0 new overlaps; `geometry.interference` 0 at the drawn pose.
- Every moving part's joint leaves exactly its motion, every value is a configuration parameter with real stops, the base is the
  parent of the first joints (or grounded), and the frames are JointOrigins on the parts.

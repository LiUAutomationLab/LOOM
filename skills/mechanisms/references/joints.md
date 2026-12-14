# mechanisms: Which joint leaves which motion

Every joint class's knowledge has a `leaves` line (the motion it leaves) and a `frames` line (how its frames are given):
`mt.describe_class` shows both.

| The part ... | Joint (typed frames) | OriginJoint kind | Value and stops |
|---|---|---|---|
| does not move (bracket, cover) | `RigidJoint` | `rigid` | none |
| turns about an axis (hinge, wheel, crank, lever) | `RevoluteJoint` | `revolute` | `angle`, `angleMin`..`angleMax` |
| slides along an axis (drawer, piston, telescoping leg) | `SliderJoint` | `slider` | `offset`, `offsetMin`..`offsetMax` |
| turns and slides on one axis (sleeve on a shaft) | `CylindricalJoint` | `cylindrical` | both |
| slides over a plane and turns on it (puck, sliding plate) | `PlanarJoint` | `planar` | `offsetX`, `offsetY`, `angle`, each with limits |
| turns about a point (hitch, ball-ended link) | `BallJoint` | `ball` | `tilt` within `coneAngle`, `heading`, `spin` |
| a pin turning and running in a slot (slotted link) | `PinSlotJoint` | `pinSlot` | `angle`, `offset` along `slotX/Y/Z` |
| turns and advances together (lead screw nut, jar lid, vice) | `ScrewJoint` (one value, `pitch`, `hand`) | - | `angle`, `angleMin`..`angleMax` |
| is already drawn in place and only needs its motion | `AsBuiltJoint` (`kind`, an axis line) | - | as the kind |

Couplings and helpers: `MotionLink`, `GearCoupling`, `RackPinion`, `CamFollower`, `JointPosition`, `ContactSet`, `Ground`,
`OriginPoint` (read a frame back where the joints put it, for `MotionTrace` or a reach target).

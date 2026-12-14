# mechanisms: A slider-crank, in words

Base: the frame with two frames of its own, the crank pivot and the cylinder axis. Crank: `OriginJoint kind revolute` on the pivot,
`crank` angle -360..360 deg (it turns all the way round). Piston: `OriginJoint kind slider` on the cylinder axis, its `offset` worked
out from the crank angle (stroke and rod length) with stops at the two dead centres. Connecting rod: a revolute on the crank pin whose
angle follows the crank. One parameter (`crank`) drives all three; `motion.sweep_clear` over -180..180 deg checks the rod clears the
cylinder. A four-bar linkage is the same with a rocker on a second base pivot instead of the piston.

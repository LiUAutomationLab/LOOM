# assembly-checks: The order, and what each check answers

1. **How is it held together?** `assembly.mates` (text only). There is one base part (fixed: `grounded = true` on its Component,
   or a Ground, or the part the others are mated onto), every other part is mated, and each mate lands on a frame a part gives
   (a JointOrigin with OriginJoint, or a point the parent part outputs), not on coordinates typed in the assembly.
   - Passing: `mate_issues 0`, `parts` says "1 fixed, n mated", `mates` says "named targets" or "part targets".
   - `free`: a part nothing mates. Mate it to the part it sits on.
   - `placed`: put in place by coordinates: its own place bindings (`cup.placeDx ... cup.placeAngle`, "its place bindings"), a
     PlaceSolid that reads it (older files), TranslateSolid / RotateSolid or a Component `at`. Replace the move with a mate onto the
     parent's frame. A part that really belongs at coordinates (the base in the world) keeps them as its place bindings, not a PlaceSolid.
   - `typed target`: a mate onto a PointXYZ written in the assembly. Give the parent a JointOrigin (or a Point output in its file)
     and mate onto that, so the part follows when the parent changes. How to write mates: skill assembly-mating.
   - `no base`: nothing is fixed. Ground the base part and mate the rest onto it.
   - "Not an assembly: it has fewer than two parts": the parts are not components. Wrap each part's solid in a
     `Geometry.Assembly.Component` (or give each part its own file), as in the example.
   - The text check cannot see geometry: a well-formed mate onto a frame in the wrong place passes it. And a part others are mated
     onto counts as fixed even without `grounded = true`; still ground the base so the intent is written down.
2. **Does it build?** `model.builds`: `builds true`, `warnings 0`. A mate onto a frame name that does not exist stops the build:
   `builds false`, `solids 0`, and the warning names it (`The parent has no joint origin called 'wallSet'. Its joint origins: wallSeat,
   ...`): use one of the names it lists. With no solids every geometric check below answers `not_applicable`.
3. **Do parts overlap?** `geometry.interference`. Passing: `interference_count 0`. Each finding names the pair, the shared volume and
   where (`wall x gusset: 980 mm3, a box of 8 x 5 x 27 mm at (0, 18, 25) mm`).
   - A small slab of overlap (one dimension a few mm): a frame or seat in the wrong place, a part on the wrong side of a face (`flip`),
     or a mate `offset` with the wrong sign. Move the frame on the parent, not the part.
   - A part wholly inside another: mated onto the wrong frame, or the part is not drawn at its own origin (drawn where it should end
     up AND mated, so it moves twice).
   - A screw in its hole or a press fit is meant to overlap: those are allowed by a person in `harness/allowances.json`
     (read it with `project.rules`) and counted in `allowed_count`. You cannot allow an overlap yourself; fix it or report it.
   - `clearance` (metres) also lists pairs closer than a gap you need (`too_close_count`), for parts that must not touch.
4. **Is every part connected?** `assembly.connected` (contact within `tolerance`, default 0.5 mm). Passing: `components 1`,
   `floating_parts 0`.
   - `floating_parts`: parts that touch nothing in the main group. A mate offset, a frame a few mm off, a seat on the wrong face:
     the part looks right but hangs in the air. Find its mate and the frame it lands on.
   - `dangling_parts`: held by one neighbour only. Often fine (a cap on a post, a wheel on an axle); a problem when the part should
     sit on two (a shelf on two brackets, a gusset between plate and wall). Two parts always each have one neighbour.
   - Interference and contact read together: a part that only "touches" because it overlaps (step 3) is not held right either.
5. **Do faces flicker?** `faces.coplanar`. Passing: `coplanar_pairs 0`. Two parts with flat faces in one plane, facing the same way
   and overlapping (two plates laid side by side in the same plane and region, a part drawn twice, a label face flush with its panel):
   the render cannot tell them apart. Usually a part drawn twice or in the same place as another; move or remove one, or set the
   thin part off its face by its real thickness. Faces touching back to back (a wall standing on a plate) are not flagged.
   **Do holes line up?** `assembly.holes`. Passing: `misaligned_holes 0`. A finding names the two parts, how far the axes are apart, where,
   and the move that puts the second hole on the first. It reads the holes from the shape, so a hole cut with a cylinder counts too. Not
   applicable when no hole carries on in another part. Put both holes on the same parameter or frame rather than typing the move.
   **What gap is left between two parts?** `geometry.gap` (`a`, `b`: names or wildcards). One of the sides the wrong way round?
   `shape.symmetry` names the parts that differ from their mirror side; ask it only when the product should be symmetric.
6. **Do fasteners fit their holes?** `fasteners.fit` (ISO screws, bolts, nuts from Threads). Each failing row says what to change:
   `overlaps plate by 120 mm3: no clearance hole` (add a clearance hole at the screw, or the screw is not in the hole);
   `size or pitch does not match` (the screw and the tapped hole or nut differ: one size for both); warnings for thread held by less
   than one diameter (longer screw, deeper tap) and a tip short of the nut (longer bolt). Put screws in holes with
   `Geometry.Hardware.FastenerInHole` / IsoFastenerSeries so the hole places them.
7. **Are welds missing?** `weld.coverage` (frame members with a Stock profile, and any part a bead joins to another; a plate with no bead at all is not seen). Passing: `unwelded_joints 0`. A finding
   names two members that touch with no bead touching both: add a weld (`weld a to b size 4 mm;` between parts, WeldAtContact inside one part) unless the joint is
   bolted or hinged on purpose. Skill weldment.
8. **Mass, centre of mass, does it stand?** `geometry.mass` gives mass, volume and size; `parts_without_material` above 0 means the
   mass is short (assign materials: AssignMaterial); `bodies.values` (`by` = mass or material) lists which parts, and where the mass sits. Compare `volume` with your hand estimate. `geometry.stability` (`upright`,
   `tip_angle`) and `motion.tip_margin` (how far the centre of mass sits inside the footprint, `tip_margin` negative = it tips as
   drawn). A low `tip_angle` (under about 10 deg for a stand or a table): widen the base, move heavy parts lower or inward. Without
   materials the centre of volume stands in for the centre of mass (the note says so). `motion.stands` drops it on a floor (MuJoCo).
9. **For moving assemblies**: the joint must be driven by a parameter (a RevoluteJoint, SliderJoint or OriginJoint `kind` with its
   angle or offset bound to one; skill mechanisms). `motion.joint_reach` (`joint`, `target`): is the target inside the joint's
   limits and do the parts move that far; `reaches false` means a stop (angleMin/angleMax) or the wrong part on the joint.
   `motion.sweep_clear` (`joint`, `steps`): rebuild through the range; `new_overlaps` above 0 with `first_overlap_at` says where
   parts run into each other: move the hinge axis, add clearance, or set the stop before that value. `motion.joint_load`: the torque
   to drive or hold it. A static assembly answers `not_applicable` ("no joint driven by a parameter").

After a fix, run the check that found it again, then the cheap ones: a moved frame can open a gap somewhere else. When the numbers
pass, look at it once (skill check-by-looking): a part mated upside down can pass every check.

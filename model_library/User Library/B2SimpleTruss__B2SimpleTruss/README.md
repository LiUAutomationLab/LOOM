# B2SimpleTruss

Independent executable B2 benchmark. Open B2SimpleTruss.mt in MT Studio.

Current composition: [high-level modelling report](../../../MT_HIGH_LEVEL_MODELLING_IMPLEMENTATION.md) and [Grasshopper blueprint](../../../GRASSHOPPER_MODELLING_BLUEPRINT.md). The root constructs a Standard Library LineAlongX and supplies it to Truss. Truss composes DivideLine, DispatchPattern, MovePoints, Interleave, three Polylines and SpheresAtPoints. Open Truss in Node → Modelling view; inspect a card to edit its actual binding or formula. Implementation details remain accessible in the shared MT definitions.

Defaults: 8 runs, 8 m length, 2 m height, 0.08 m joint radius. Eight runs means
16 subdivision intervals, 17 native sphere joints and three native beam polylines
containing 31 straight segments. Run count is bounded to 2–64.

The root calls library/Truss.mt. Division, alternation, offsets, weaving and
connectivity are MT-authored. Geometry/DivideLine is also an MT algorithm;
Polyline and Sphere are generic Open CASCADE primitives.

Explicit outputs: beams (bottom/top/web), joints, jointCenters. In 3D, turn
point centers off to inspect native spheres independently; beams and joints
have separate visibility controls. Joint 6 is at (3,0,0) m for the defaults.

Run count 11 should produce 23 joints. Check the MT default, then Undo.
Save only intentional changes. The GH reference has not been numerically compared.

[Implementation and test report](../../../B2_SIMPLE_TRUSS_IMPLEMENTATION.md)

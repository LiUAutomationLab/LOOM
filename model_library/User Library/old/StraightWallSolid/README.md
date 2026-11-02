# StraightWallSolid

Independent MT Studio project for a newly authored implementation of StraightWall.

Status: executable native solid. Open StraightWallSolid.mt in MT Studio.

2026-10-28: Wall now composes four operations, including the reusable Standard Library PrismaticSkeleton and LineAlongX. See [the high-level modelling report](../../../MT_HIGH_LEVEL_MODELLING_IMPLEMENTATION.md). Its loops live in reusable shared definitions; its solid and twelve ordered skeleton lines are preserved.
Defaults: length 5 m, thickness 0.27 m, height 2 m; native volume 2.7 m³.

The root calls library/Wall.mt. Wall composes library/Footprint.mt, a native
ExtrudeClosedProfile instance, an independent axis and an MT-authored twelve-edge skeleton.
Footprint defines all four corner coordinate formulas in MT and calls ClosedPolygonProfile.
The four explicit outputs are solid, axis, skeleton and footprint.

Configure or the 3D inspector edits MT defaults. Height 3 m should produce 4.05 m³.
Undo before leaving after demonstration edits, or save an intentional change and reopen it.

The original comparison model remains at `User Library/DescriptorReview/StraightWall.mt`. Do not copy its fixed per-member declarations into this project. Compare root and project-wide authored instance counts, shared definitions, runtime generated geometry, and parameter-change behavior.

See [the comparison plan](../../../BENCHMARK_REIMPLEMENTATION_PLAN.md).
See [the implementation and test report](../../../STRAIGHT_WALL_SOLID_IMPLEMENTATION.md).

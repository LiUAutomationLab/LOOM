# RibFrameCollections

Independent MT Studio project for a newly authored implementation of RibFrameRectangles.

Status: implemented variable-count straight-line frame. Open RibFrameCollections.mt, then Configure.
Defaults: 7 ribs, 8 m length, 4 m width, 3 m height. Count range: 2–64.
The baseline produces 28 points and 52 lines; 11 ribs produce 44 points and 84 lines.

The root calls library/Frame.mt. Frame authors ordered positions, rib creation and adjacent rails
using explicit MT loops. RectangularRib.mt constructs four points and four edges;
ConnectRibs.mt joins matching corners. Named List<Line> outputs are ribs and rails.
All modelling laws and connectivity are in these MT files. This is a wireframe, not solid members.

The original comparison model remains at `User Library/DescriptorReview/RibFrameRectangles.mt`. Do not copy its fixed per-member declarations into this project. Compare root and project-wide authored instance counts, shared definitions, runtime generated geometry, and parameter-change behavior.

See [the implementation report](../../../RIBFRAME_COLLECTIONS_IMPLEMENTATION.md) and
[the comparison plan](../../../BENCHMARK_REIMPLEMENTATION_PLAN.md).

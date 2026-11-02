# Independent benchmark reimplementations

2026-10-27. User instruction: build the three revisited MT examples as completely new MT Studio projects so modelling efficiency and node counts can be compared with the originals.

Priority update: ThreeSectionWingLoft is deferred at the user's request. B2 Simple truss now has an independent, tested straight-baseline implementation; see [the B2 implementation and remaining limits](B2_SIMPLE_TRUSS_IMPLEMENTATION.md). Next is B3 Sloped roof, followed by B4 Diagonal triangular panels and B5 Woven curves. See [B2–B5 links and test goals](B2_B5_TEST_GOALS.md). B3–B5 remain pending.

## Project separation

| Original comparison model | New MT Studio project | Planned root MT |
|---|---|---|
| DescriptorReview/RibFrameRectangles.mt | RibFrameCollections | User Library/RibFrameCollections/RibFrameCollections.mt |
| DescriptorReview/StraightWall.mt | StraightWallSolid | User Library/StraightWallSolid/StraightWallSolid.mt |
| DescriptorReview/ThreeSectionWing.mt | ThreeSectionWingLoft | User Library/ThreeSectionWingLoft/ThreeSectionWingLoft.mt |

All three project roots have been created through MT Studio's project-registration function and each has its own `library/` directory. They are independent projects, not replacements inside DescriptorReview and not new Codex chats.

**Status: RibFrameCollections and StraightWallSolid are implemented and tested in independent projects.** ThreeSectionWingLoft remains a registered folder without an implemented root model. See [the frame comparison](RIBFRAME_COLLECTIONS_IMPLEMENTATION.md) and [the wall implementation/comparison](STRAIGHT_WALL_SOLID_IMPLEMENTATION.md).

The original three source files were hashed before setup and verified byte-for-byte unchanged afterward. Their current executable geometry and authored-root counts are captured in `tests/benchmarks/revisit_baselines.json`. The eight-case manifest retains the original baseline source paths and adds separate, explicitly pending reimplementation targets.

## Comparison rules

Measure each new implementation against the original at matching parameters and comparable graph detail:

1. Visible top-level nodes, with the same expansion policy recorded.
2. Total manually authored method instances across the root and all project-owned helper MTs. Root MT count alone is insufficient.
3. Shared library definitions used, reported separately from project-owned definitions; any new shared helpers must be included in the explanation.
4. Explicit geometry declarations and manually repeated source blocks. Record source size as context, without penalizing readable multiline MT.
5. Generated geometry counts, dimensions, topology and provenance. Generated runtime instances are distinct from authored nodes.
6. Parameter-change effort: edits needed to change count/dimensions, resulting source changes, and save/reopen behavior.
7. Compilation/evaluation timings under recorded input and cache conditions if performance comparisons are made. Fewer nodes alone do not establish faster execution.

The reduction should come from reusable MT definitions, collection algorithms and parameterized geometry. Collapsing a group changes the visible-node metric but does not reduce the authored-instance metric.

## Captured original roots

| Model | Root authored method instances | Descriptor imports | Expanded recipe method instances | Geometry baseline |
|---|---:|---:|---:|---|
| RibFrameRectangles | 22 | 0 | 94 | 28 points, 52 lines |
| StraightWall | 20 | 0 | 28 | 14 points, 13 lines |
| ThreeSectionWing | 19 | 1 | 19 | 7 points, 8 lines |

These are explicitly root/source and recipe metrics, not a measurement of rendered canvas boxes. The final comparison must include reachable project-owned helper definitions and a recorded UI expansion state.

## Implementation order and acceptance

1. **RibFrameCollections:** one reusable rectangular-rib method, ordered positions and configurable rib count, named ribs/rails, correct connectivity and member provenance. Match the original seven-rib baseline before testing other counts. New result/profile contracts must remain explicit.
2. **StraightWallSolid:** an executable closed rectangular profile and actual backend extrusion. Verify a closed valid solid and the nominal 2.7 m³ volume, while preserving independent axis/skeleton outputs.
3. **ThreeSectionWingLoft:** one reusable executable profile transformed into three sections, actual skin construction and explicit mirroring. Preserve the baseline skeleton and independently verify the additional curves/surfaces.

Each root is to be newly authored. Share general Standard Library components where appropriate; put project-specific MT definitions in that project's `library/`. Preserve the original models as comparison cases and continue their baseline regression checks when shared library behavior changes.

The readable `for each` / `append` syntax is now implemented and used by generic Map and the new frame. MT1's listed frame requirements have executable coverage; this does not add benchmark cases or establish Rhino/GH numerical equivalence. Work remains local on `codex/grasshopper-benchmarks`.

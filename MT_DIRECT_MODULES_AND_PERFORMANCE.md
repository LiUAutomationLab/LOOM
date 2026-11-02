# Direct MT modules and B3 update performance

Implemented locally on `codex/grasshopper-benchmarks`, 2026-10-29. No commit/push.

## Current source contract

The canonical executable MT form is methodSignature + configuration + algorithm.
Declare real reusable instances directly with `module Class instance;` inside
algorithm, loops or branches. Bind their inputs in that same lexical region.
There is no components wrapper in new canonical source or the Node insertion
call template. Public outputs explicitly reference algorithm.instance.port.

```mt
algorithm {
  let List<List<Curve>> beamRows = [];
  for each trussIndex in range(inputs.trussCount) {
    module Geometry.Curves.LineAlongX baseline;
    baseline.originY = trussIndex * inputs.spacing;
    baseline.length = inputs.length;

    module B2SimpleTruss.library.Truss truss;
    truss.baseline = baseline.line;
    truss.runCount = inputs.runCount;
    truss.height = inputs.baseHeight + trussIndex * inputs.heightStep;
    truss.jointRadius = inputs.jointRadius;
    append truss.beams to beamRows;
  }
  module Collections.Lists.Flatten<Curve> flatBeams;
  flatBeams.rows = beamRows;
}
```

A module declaration is a typed call declaration, not immediate execution before
its bindings exist. The existing planner resolves call dependencies and rejects
cycles; procedural let/check/loop/if/append statements retain their ordering.
Inputs bind once in the declaring lexical region. Loop instances execute per
ordered item; only the selected branch executes, but empty loops and both branches
are type-checked. Locals do not leak out of loops/branches. No new scheduling or
model-specific backend algorithms were introduced.

Migration changed 38 files: 33 Standard Library definitions and five B2–B5 User
composition files. The other Standard definitions already needed no components
wrapper. Public ports/defaults/runtime capabilities remain the same; diagram pin
IDs move from body:components.* to body:algorithm.* with coordinates preserved.
The pre-migration files are retained in tests/fixtures/library_pre_direct_modules.zip.
Original DescriptorReview models, legacy projects and paused ThreeSectionWingLoft
were not migrated. Legacy components/expressions and geometry/collections remain
readable. Their support is compatibility, not the new Node template.

KG indexes direct module instances under Algorithm and retains their actual source
and binding dependencies. The catalogue and index versions were bumped. Node
modeller still derives nodes from MT declarations, and wiring edits patch the MT
source span. Collections and Geometry remain library namespaces, not body phases.

## Performance corrections

- Empty or identity-only remap mappings return without traversing the workspace
  or parsing its strings as Python expressions. Nontrivial identity remapping
  still works and does not mutate its input.
- 3D reuses geometry from the exact accepted source workspace when its source,
  file, geometry and recipe match. Uncompiled source, different files, changed
  legacy geometry and recipe overrides cannot reuse that result.
- The preview endpoint reuses its own evaluated workspace for matching defaults.
  Explicit parameter overrides still evaluate the requested changed parameters.
- Studio negotiates a lossless shared-workspace transport: repeated object/list
  payloads are transmitted by reference and restored before UI use. The duplicate
  geometry.wireframe aliases the top-level wireframe. All port values, traces,
  mesh triangles and inspector information remain present after hydration. Normal
  API clients keep the original JSON contract. This is derived transport data,
  not another source of truth, persisted model, or geometry cache.
- Large negotiated responses use gzip when the client accepts it. No compression
  is forced on other clients or when gzip has quality zero.

Warm local B3 backend parameter edits measured 1.08–1.39 s, previously 3.97–4.70 s.
Sharing adds 0.15–0.30 s and JSON encoding about 0.09–0.10 s. Plain shared payloads
are about 17.1 MB versus 43.5 MB before. Actual localhost HTTP requests including
sharing, compression and transfer measured 1.51–1.83 s with 1.65 MB transferred.
These are local measurements, not a guarantee for all counts or browser hardware.
The nominal geometry is unchanged: 85 spheres, 32 curves, 73,780 preview triangles.

Remaining performance work: dependency-based incremental evaluation, lightweight
on-demand trace inspection, smaller undo snapshots and persistent renderer/GPU
resource updates. This change does not claim those are implemented. Counts still
scale model work, and normal source edits still evaluate the full MT program.

## Verification

- 176 affected Python tests passed across the final regression run (175 passes)
  and the isolated final B1 HTTP retest (1 pass). The latter fixed only its old
  components-scope test payload, not implementation behavior.
- All 75 selected UI helper checks passed; the production build passed.
- Collections/Geometry language audit: 133 files, zero errors. All 150 Standard
  Library files remain canonical, with zero catalogue problems.
- The complete-suite snapshot ran 429 tests before source-based test expectations
  were updated: 339 passed, 90 failed. Comparison with the prior snapshot showed
  45 older failures and 45 additional obsolete scope/source assertions or edit
  targets. Those additional cases are covered by the passing affected tests.
  Two obsolete failures from the prior snapshot already pass. The whole suite
  was not rerun after updating expectations and is not claimed green; 45 older
  workflow/missing-fixture failures remain outside this change.
- Browser: B3 nominal preview has 85 joints, 32 curves and 85 native solids.
  Spacing 2→2.1 updated the MT draft and geometry, Undo restored 2, Redo restored
  2.1, and a final Undo restored 2. Server logs show configuration/edit requests
  with no extra /api/library/evaluate requests in that workflow.
- Opening TrussArray → loop body shows actual baseline/truss nodes and their
  connection. Script view shows their direct module declarations. KG lists
  algorithm.each_trussIndex.baseline, algorithm.each_trussIndex.truss,
  algorithm.flatBeams and algorithm.flatJoints, with no Components body section.
- Source editing, save/reopen, stale saves, node input binding edits, typed ports,
  loop empty-input checks, legacy wrapper execution, native geometry and positions
  are covered by the tests. Shared JSON transport round-trips every B3 value,
  mesh and graph field exactly; ordinary API clients remain compatible.
- All User files outside the five intended migrations match the previous source
  checkpoint. All User files match the post-migration checkpoint after browser
  verification; no temporary browser edits were saved.

Screenshots: output/direct-module-b3-loop.png,
output/direct-module-b3-loop-source.png and output/direct-module-kg.png.

Immediate user check: refresh Studio, open B3SlopedRoof in 3D and change spacing,
height step and joint radius. Confirm the response feels faster; Undo/Redo each.
Open TrussArray's loop in Nodes and Script to compare the same actual calls.
Check CircularSection still shows three connected MT nodes. Larger-count latency
still warrants separate measurements before adding incremental evaluation.
Evidence: output/direct-module-migration.json, output/b3-parameter-after.json,
output/b3-parameter-http-after.json, output/direct-module-performance-tests.log,
output/direct-module-b3-b5-tests.log, output/direct-module-regression.log,
output/direct-module-full-suite.log, output/direct-module-ui-final.log and
output/direct-module-language-audit.json.

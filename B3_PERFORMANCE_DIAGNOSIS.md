# B3 parameter latency diagnosis — 2026-10-29

Current update: [direct module declarations and performance fixes](MT_DIRECT_MODULES_AND_PERFORMANCE.md).
The implementation below records the earlier delivery; components wrappers have
now been removed from the canonical Standard Library and B2–B5 compositions.


Diagnostic only; no application, MT source or modelling semantics were changed.
Timings are local Python calls, not browser end-to-end measurements.

## Measurements

- Initial authored workspace: 4.99 s.
- Warm parameter edits: spacing 4.11 s, heightStep 3.97 s, jointRadius 4.70 s.
- Each edit response: approximately 43.5–43.6 MB uncompressed JSON; JSON encoding 0.24–0.26 s.
- Stage run: edit 5.35 s; identity remap 3.14 s; recipe evaluation 1.50 s; workspace catalogue compilation 0.40 s. Catalogue time excludes any separate library-source inventory work. Timings vary with caches/process startup.
- Remap mapping was empty. A process-local diagnostic bypass of that empty remap returned the same nominal 85 meshes without warnings in 2.25 s. This was an experiment, not a committed optimization or complete equivalence test.
- Preview request: another 1.19 s, with two recipe evaluations (0.44 s and 0.38 s), and 17.54 MB JSON.
- Default B3: 393 traced MT calls, 85 sphere meshes, 73,780 preview triangles.

## Causes and code evidence

1. `studio_source_editing.authored_workspace` calls `studio_model_editing._remap(result, identities)` even when identities is empty. `_remap` recursively visits the whole result and `_remap_expression` attempts Python AST parsing/walking on strings. The instrumented stage measured 3.14 s of work that cannot rename anything for this B3 source. Profile overhead increases its profiled duration; do not confuse profiled seconds with normal latency.
2. Workspace data is duplicated: geometry is 17.52 MB (including its wireframe), top-level wireframe another 17.52 MB, body_graph 6.53 MB, catalogue 2.05 MB. Wireframe program_trace is 10.05 MB, meshes 4.15 MB, port_results 2.12 MB. Body nodes contain trace-derived inputs/outputs again, and the contract repeats evaluated outputs.
3. `ui/src/ThreeWireframe.jsx` requests `/api/library/evaluate` after `LibraryWorkspace.editParameter` receives the already evaluated configuration workspace. `studio_library_workspace.evaluate_library_workspace` constructs `library_workspace` (one evaluation) and then calls `evaluate_point_line_recipe` again. In 3D, the edit path therefore entails three recipe evaluations rather than reusing the accepted draft result.
4. Every change rebuilds the full workspace. Native sphere/polyline caches exist, but there is no MT dependency-based incremental evaluation. JSON snapshots/history, parsing, copying and rebuilding the Three.js scene add unmeasured browser work. The server currently sends plain JSON without response compression.

## Recommended order

1. Safely bypass identity remapping for an empty/identity-only mapping; preserve tests for actual identifier remaps and source persistence.
2. Reuse the accepted draft wireframe in 3D and remove duplicate evaluation in the preview handler. Match source/catalogue revisions so stale results cannot replace newer edits.
3. Send each mesh once, avoid duplicate workspace wireframes, keep normal port/graph data lightweight, and fetch detailed traces on demand. Keep all declared values and source provenance inspectable.
4. Keep camera/renderer and unchanged GPU resources during parameter updates; profile browser time before broadening changes. Add geometry instancing and dependency-based reuse only behind correctness tests.

This does not require changing MT layout rules or moving modelling into Python. Removing the components wrapper would improve syntax but would not cure these measured bottlenecks.

Evidence: output/b3-parameter-timing.json, output/b3-parameter-stage-timing.json,
output/b3-parameter-profile.txt, output/b3-empty-remap-experiment.json.

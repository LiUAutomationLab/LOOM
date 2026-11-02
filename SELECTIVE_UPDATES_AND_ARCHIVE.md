# Selective preview updates, current benchmarks and Standard Library sanity

Implemented locally on codex/grasshopper-benchmarks, 2026-10-29. No commit/push.
MT source remains the durable model. The preview and caches are derived data.

## Active projects and preserved archive

Only B1–B5 are active benchmarks in tests/benchmarks/manifest.json. The three
original MT comparisons are now archived_benchmarks, retaining their historical
measurements. B1 retains its existing GrasshopperBenchmarks folder name so its
current references remain stable. Its two small map proof files are supporting
examples, not additional benchmarks. B1/B2 Instance entry documents still use the
supported legacy wrapper syntax; their reusable Standard Library definitions use
the canonical structure. No new unsupported geometry is claimed.

| ID | Active source |
|---|---|
| B1 | model_library/User Library/GrasshopperBenchmarks/B1VariableThicknessPipe.mt |
| B2 | model_library/User Library/B2SimpleTruss/B2SimpleTruss.mt |
| B3 | model_library/User Library/B3SlopedRoof/B3SlopedRoof.mt |
| B4 | model_library/User Library/B4DiagonalPanels/B4DiagonalPanels.mt |
| B5 | model_library/User Library/B5WovenCurves/B5WovenCurves.mt |

Ten previous projects moved beneath model_library/User Library/old: ConceptAircraft,
ConceptAircraft2, DescriptorReview, Examples, CollectionLogicProof, PortBenchmarks,
RibFrameCollections, StraightWallSolid, ThreeSectionWingLoft and gbgf. They were
not deleted. A byte snapshot preceded the moves. MT references to moved classes
now explicitly use old.Project.Class paths; there are no hidden class aliases.
Existing geometry and source inspection remain available, including KG visualization.
Archived/missing projects are excluded from the active project chooser and default
chat/KG project index. Original hashes remain historical; separate archived hashes
account for the explicit reference changes. ThreeSectionWingLoft remains paused.
Future B-number project folders can be added without changing the five-current-case
assertion until their benchmark registration is deliberately expanded.

Archive evidence: output/user-project-archive.json, output/user-projects-pre-archive.zip,
model_library/User Library/old/README.md, tests/test_standard_sanity_archive.py.
No Standard Library MT source hashes changed during archive/preview work.

## Persistent 3D preview

The renderer, OrbitControls, camera and scene survive parameter changes. Native
meshes reconcile by public geometry ID. Unchanged meshes retain their geometry,
materials and position buffers; changed shapes update their existing objects.
Removed shapes dispose their GPU resources. Topology changes correctly resize
positions, indices and normals. The line batch uploads only when its segments
change. Point markers reconcile by ID, and obsolete selections are removed.
Selections use MT collection paths, declared station indices and discrete source
addresses when available. A B4 cell [1,1] therefore remains selected when a changed
grid width moves it to a different flat list index. Missing cells clear the
selection; ambiguous duplicate addresses are not guessed. Small addresses are
shown directly instead of being reduced to an unhelpful item count.
A Fit view button deliberately reframes the current geometry. Switching source
files starts a new scene. Orbit damping can continue settling after a drag; a
parameter update itself does not reset the camera or its target.

Browser B3 checks: a radius edit updated 85 meshes, created none, and left the
beam buffer unchanged. Reducing trussCount 5→3 retained 51 meshes, removed 34,
and changed the beam batch to 26 curves. The selected joint [1][6] survived both
edits; the camera target and settled view survived. Undo/Redo is checked below.

## Bounded MT-call reuse

Studio requests opt in to a process-local pure-call cache. Keys include typed
inputs, lexical call identity, the called MT definition and its transitive static
and selected-Method dependencies. Source changes invalidate dependent results.
Failures are not cached. Entries are deserialized into independent values so a
caller cannot mutate another evaluation. Cache payloads are bounded to 64 MiB,
2,048 entries and 2 MiB per entry. Large solid-list aggregations are not cached;
reusing their individual producers avoids hashing/copying entire mesh lists.
No modelling law, station formula or geometry layout moved into Python.

The correctness reference is ordinary full MT evaluation. A local API request
with X-MT-Evaluation: full disables MT-call reuse. Native kernel caches retain
their existing behavior. Normal requests expose optional top-level evaluation_stats;
these diagnostics do not enter wireframe identity, saved source, or undo geometry.
Result traces include reused result snapshots and remain equal as structured data to full
result traces. Node inspection labels this as an MT call trace rather than
claiming every recorded call executed again in the current request.

A correctness comparison exposed old provenance aliasing: callee annotations could
mutate a caller's input record through shared lists. Calls now receive independent
input values. Full and reused evaluation match exactly, including points, curves,
solids, UV data, native metadata, stable IDs, source provenance and result traces.

## Measured limits

benchmark_selective_updates.py changes only unsaved parameter drafts and compares
reused evaluation with full evaluation. Both timed radius changes introduce a new
native radius, avoiding an unfair cold-versus-already-meshed comparison.

| B3 case | Joints | Preview triangles | Reuse, new radius | Full, other new radius |
|---|---:|---:|---:|---:|
| 2 trusses × 3 runs | 14 | 12,152 | 0.32 s | 0.33 s |
| 5 trusses × 8 runs | 85 | 73,780 | 1.52 s | 1.60 s |
| 8 trusses × 12 runs | 200 | 173,600 | 3.72 s | 3.90 s |

All three reused results match the same-source full result exactly. A nominal
radius edit executes 85 sphere calls and 13 MT aggregation calls, reusing 53 call
subtrees representing 295 logical calls; it executes zero polyline operations.
The geometry backend still has to build the changed spheres. These timings are
single local observations, not a guaranteed speedup or a Rhino/GH comparison.

Retained MT-cache payloads measured approximately 1.1, 6.3 and 14.7 MB. The Windows
validation process peaked around 288, 554 and 961 MB while holding reused and full
reference workspaces and native caches in the same process. That is not a claim
that a single UI request consumes those amounts. Total memory, bulky workspace
traces and undo snapshots still need attention; the 64 MiB limit applies only to
this MT cache. General scheduling, smaller history snapshots, on-demand trace
loading, surface-generalization and Rhino/GH reference measurements remain future
work. B1's existing open ruled shell is not a solid/smooth general loft.

## Standard Library audit

All 150 files validate against the latest canonical contract: 22 algorithms,
22 compositions, 37 expressions, 37 primitive-boundary forms, 16 interfaces and
16 domain declarations. Method nodes come from direct module declarations in
algorithm, with no components/expressions/primitive body wrappers. Configured
value inputs, explicit public outputs and native argument routing validate.
There are zero unresolved Standard dependencies and zero User/archive dependencies.
The Collections/Geometry language audit covers 133 files with zero errors.

Catalogue runtime declarations still include definition_only and partial methods.
Structural validity does not make those executable; no support status was upgraded
by this audit. Reports are output/standard-latest-sanity.json and
output/standard-latest-language-audit.json. The new-file UI starter was still using
the old geometry wrapper and now generates the canonical direct-module algorithm.

## Verification and immediate checks

- 199 affected Python tests passed in the combined regression run. A final
  25-test archive/starter check passed after preserving original newline bytes;
  that includes one additional starter test, for 200 distinct verified cases.
- All 80 selected UI helper tests passed; the production build passed.
- Source/draft/save/reload, stale saves, native geometry, exact cache/full equality,
  dependency invalidation through selected Methods, cache eviction, archive
  integrity and default KG project scope are covered.
- Browser B3: custom orbit and joint [1][6] selection survive radius/count edits
  and Undo/Redo. Count and radius were restored to 5 and 0.04; no draft was saved.
- Browser B4: columns 5→6 moves selected cell [1,1] from panel 5 to panel 6.
  Undo restores columns 5 and panel 5; the source address remains [1,1].
- Browser B5: twist 0→1.6 updates one native support face and both curve families;
  the camera and rowCurves 2 selection remain unchanged. Undo restores twist 0
  and the two-triangle flat support. No draft was saved.
- Browser library shows the five current project folders and old with all ten
  archived projects. B1 retains its GrasshopperBenchmarks folder name.
- All archived file bytes equal the pre-move snapshot except explicit MT class
  reference relocation. Original CRLF/LF styles are retained. All active and
  Standard MT files match the final source checkpoint after browser tests.
- No full-repository green claim: the earlier complete suite had workflow and
  missing-fixture failures. Historical tests assuming old projects are active
  also need fixture/scope modernization; the current acceptance set is B1–B5.
  This delivery verifies the affected subset and archive compatibility, not every
  historical agent/reuse workflow. Rhino/GH numerical reference runs remain pending.

Evidence: output/selective-archive-final-tests.log,
output/selective-archive-final-sanity.log, output/selective-ui-final.log,
output/selective-preview-build.log, output/selective-b3-scaling.json,
output/standard-latest-sanity.json, output/standard-latest-language-audit.json,
output/selective-post-archive-source-hashes.json and screenshots:
output/selective-b3-restored.png, output/selective-b4-cell-preserved.png,
output/selective-b5-twist.png, output/active-benchmarks-and-old.png.

Refresh Studio. In B3, orbit the scene, select a joint and change jointRadius.
The view and selection should remain. Change trussCount, then Undo/Redo. Use Fit
view after a large dimensional change. Open old to inspect an archived model.
Check B4 count/offset and B5 phase/twist changes as further acceptance checks.
No temporary browser edits are to be saved by the verification run.

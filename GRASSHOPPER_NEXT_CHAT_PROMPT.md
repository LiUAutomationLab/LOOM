# Prompt for the next MT Studio chat

2026-11-02 student distribution: the user explicitly requested publishing the
latest application to `main`. The local `main` now preserves the development
history and GitLab's original main history through a merge. README and setup
have been updated for students. See [release verification](STUDENT_RELEASE_VERIFICATION.md)
for exact checks and limitations. Earlier branch/scope/publishing instructions
below record history; inspect current Git state before further release work.

Latest application delivery: [SaddleRoof space-frame and diagrid demonstrations](SADDLE_ROOF_IMPLEMENTATION.md).
Two User MTs and 13 reusable Standard MTs generate native bilinear saddles,
explicit MT space-frame/diagrid topology, flat-capped solid circular members and
columns to ground. New Python geometry is a generic Cylinder primitive only.
SaddleRoof is a demonstration project, not B6; the B1–B5 reference acceptance
sequence remains unchanged. General ribs/offsets, rounded caps, fused joints and
trimming remain unsupported. Temporary browser parameter/layout edits were undone.

Immediate priority: [B2 numerical reference acceptance](B2_REFERENCE_ACCEPTANCE.md).
Read `tests/benchmarks/reference/b2/acceptance.json` and `cases.json`.
The three MT cases pass local native/arithmetic checks; no actual GH capture
exists because the user confirmed Rhino is unavailable. A pinned official
definition and portable host capture package are under `output/grasshopper-reference`.
The Rhino adapter is prepared but unexecuted. Do not substitute MT or analytic
data for a GH capture, or advance B3 reference acceptance until B2 actually passes.
Then follow B3 → B4 → B5. Keep B1 smooth loft separate.

2026-10-30: [active B1–B5 migration audit](ACTIVE_BENCHMARK_MIGRATION.md).
All 11 active MTs, including examples and library helpers, now use explicit
signatures/configuration and direct module calls in one algorithm. Six remaining
legacy files were migrated. Typed nested loft calls use the existing native
backend, and KG resolution follows B3's explicit B2 Truss dependency.

Current delivery: B1–B5 are the active benchmark set. Previous User projects are
under `model_library/User Library/old`. See [selective updates, archive and the
latest Standard Library audit](SELECTIVE_UPDATES_AND_ARCHIVE.md). Older scope
and implementation notes below are historical where they differ.


Current handoff (2026-10-29): read `MT_DIRECT_MODULES_AND_PERFORMANCE.md` first, then `B3_B5_IMPLEMENTATION.md`. B3–B5 now have
independent projects, 15 new Standard Library MTs, nested typed ports, native
faces/interpolation/bilinear sampling, and a KG Algorithm visibility correction.
The user authorized these later priorities; the original B1-only sequence below
is historical. Preserve the single-algorithm architecture and original MT models.
Review the new source/Node/3D workflows and remaining regression failures before
expanding capability. ThreeSectionWingLoft remains paused. Do not publish or bypass
the earlier publishing rejection.


Work in `C:\Users\mehta77\Downloads\cadagent_mt_only` on the local branch
`codex/grasshopper-benchmarks`. Read `GRASSHOPPER_BENCHMARK_ROADMAP.md`, then
inspect the current code and representative MT files. The goal is
Grasshopper-level **geometry automation**, not merely a Grasshopper-looking
canvas. The five McNeel examples in the roadmap are the benchmark suite.
Preserve `ConceptAircraft`, `Fuselage`, and `Wing` as separate MT files.

## First task: understand the existing system before editing it

Do a genuine end-to-end pipeline audit. Do not rely on README claims, prior
chat summaries, or the roadmap alone. Follow data through actual functions,
API handlers, UI state, and tests. Start by checking `git status`, the current
branch, and any uncommitted user changes. Read the relevant code, then trace
at least two real examples: `User Library/old/ConceptAircraft/ConceptAircraft.mt`
with its Wing and Fuselage templates, and a smaller executable example such
as `DescriptorReview/RibFrameRectangles.mt` or `StraightWall.mt`.

Map these paths and distinguish their data structures and sources of truth:

1. **File and library lifecycle:** project/file creation, source loading,
   class discovery, namespace resolution, saved source versus unsaved draft,
   and save/reload. Start with `studio_server.py`, `studio_library.py`,
   `studio_library_workspace.py`, `studio_source_editing.py`, and
   `mt_source_document.py`. Identify exactly what is persisted, what is
   temporary, and how stale-source conflicts are detected.
2. **MT language and compilation:** inspect `mt_descriptor.py`,
   `kg2_methods.py`, `mt_composites.py`, `mt_composite_recipe.py`,
   `mt_descriptor_compile.py`, `recipe_contract.py`, and
   `recipe_parameter_binding.py`. Trace MT source to parsed descriptor, scoped
   catalogue, method signatures, composite expansion, recipe/graph objects,
   typed bindings, validation, and diagnostics. Identify which constructs are
   accepted by the current parser versus merely described in library MTs.
3. **Geometry execution:** inspect `point_line_evaluator.py`, the standard
   library geometry MTs, and `ui/src/ThreeWireframe.jsx`. For every relevant
   operation, distinguish catalogue availability from actual execution and
   preview capability. Trace parameter overrides, units, coordinate frames,
   operations, unsupported warnings, wireframe/curve outputs, and the 3D
   scene. Confirm whether lofts, surfaces, solids, multi-point splines,
   mirrored geometry, and collections really evaluate; do not infer support
   from a method name or a 3D icon.
4. **Node authoring and source relationship:** inspect
   `ui/src/NodeModeller.jsx`, `ui/src/useModelEditing.js`, `ui/src/ModelSource.jsx`,
   and the relevant server endpoints. Trace one parameter edit, one method
   insertion/connection, a preview, a save, and a reload. Determine whether
   each graph edit generates a durable MT source patch or changes only a
   temporary recipe. Record what node layout stores separately from model
   semantics. Inspect composite collapse/drill-in, selection, and whether
   output geometry is modelled separately from method instances.
5. **Knowledge data:** inspect `mt_knowledge.py`, `mt_index_extract.py`,
   `kg1_contract.py`, `kg2_methods.py`, `studio_database.py`,
   `ui/src/KnowledgeExplorer.jsx`, and `ui/src/CurrentMtView.jsx`. Trace
   `.mt` -> SQLite revision/element/binding records -> KG projections. Locate
   `standard.db`, `user.db`, and `chat.db` from code, and distinguish each
   database's responsibility. Explain project scoping, revision hashes,
   unsaved-draft indexing, and how KG observations differ from executable
   geometry. Do not claim that a KG match proves a valid geometry edit.
6. **Agent and plan/apply workflow:** inspect `studio_chat.py`,
   `studio_chat_agent.py`, `studio_chat_skills.py`,
   `studio_chat_construction.py`, `studio_chat_replies.py`, plus the reuse and
   replacement planning modules and their UI consumers. Trace question ->
   intent routing -> scoped tools/SQL/KG evidence -> response -> plan preview
   -> validation/approval -> source modification, where implemented. State
   clearly what is deterministic, what invokes an LLM, what is read-only,
   which edits require user approval, and what is unsupported or hardcoded.
7. **Frontend integration:** inspect `ui/src/App.jsx` and the 3D, Node, MT
   Source, KG, and Chat views. Trace selected-file state, parameter state,
   cross-view geometry selection/highlighting, popouts, and refresh after
   source changes. Verify behavior with the app or existing browser tests
   where practical; do not infer UI behavior only from component names.

Before substantial implementation, report the audit to me. Include an
end-to-end diagram for saved and unsaved flows, a capability matrix with
`works`, `partial`, `definition only`, `unsupported`, or `unknown`, and a
shortcomings list ranked by impact. Ground each conclusion in file/function
references and a test, runtime observation, or explicit code path. Identify
any contradictions between docs, MT declarations, catalogue entries, preview
behavior, and source persistence. State uncertainties honestly. The audit
should make clear what must be retained, extended, replaced, or left alone.
Share this report as a progress update, then continue with B1 unless I
redirect you.

## Then implement the first benchmark

Using the audit, compare current capabilities against B1 (the
variable-thickness pipe) and the other four benchmarks. Choose the smallest
coherent B1 vertical slice: ordered station collection, profiles, executable
loft or a clearly identified and tested geometry-backend spike, useful 3D
preview, compact method-level node projection, and traceability from a
generated station to its node, parameter bindings, and MT source. Do not
claim B1 complete while the surface operation remains descriptive only.

Requirements for design and implementation:

- MT source is the durable authoring model. A canvas edit must compile back
  to a validated MT source change or be clearly labelled an unsaved preview.
- Distinguish a method definition, a method instance, its output collection,
  and each generated geometric element. Keep stable IDs and source mappings.
- Make collection shape, ordering, units, and data-matching policy explicit.
  Do not silently apply Grasshopper's repeat-last behavior.
- Do not show one default visible node for every generated point, line, or
  scalar. Keep top-level component boundaries and independently expandable
  groups; reveal generated members through zoom, drill-in, and inspection.
- Show runtime support, invalid inputs, stale results, and geometry errors
  honestly. The KG is for discovery and evidence, not the geometry solver.
- Preserve unrelated/user-created changes. Follow existing code patterns
  where appropriate and change only what the benchmark actually requires.
- Test geometry invariants and collection semantics, parser/compiler and
  recipe contracts, source round-tripping, graph interactions, and 3D
  framing/linked selection in proportion to the implementation.
- Give periodic progress updates. Run relevant backend and frontend tests,
  verify changed 3D/UI behavior with desktop and mobile screenshots, and
  leave the dev server running with its URL if frontend changes require one.

The local `mt-only` baseline commit is `ec4605b`; the roadmap and prior prompt
were committed on this branch as `be7a5cd`. An attempted push to the
configured GitLab remote was blocked by the workspace's external-publishing
review. Do not work around that rejection or assume either branch exists
remotely. Check actual Git state; retry remote publication only with specific
authorization and permission.

At the end, report which B1 criteria pass for graph, geometry, 3D,
provenance, and source round-trip; what remains unsupported; tests run; and
the local commit/branch state. Do not start B2-B5 until B1 works end to end
or I change the priority.

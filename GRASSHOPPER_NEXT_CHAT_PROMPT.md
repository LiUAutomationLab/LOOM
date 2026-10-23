# Prompt for the next MT Studio chat

Work in `C:\Users\mehta77\Downloads\cadagent_mt_only` on branch
`codex/grasshopper-benchmarks`. Read
`GRASSHOPPER_BENCHMARK_ROADMAP.md` first. The goal is to make MT Studio deliver
Grasshopper-like **geometry automation**, not merely a Grasshopper-like canvas.
Use the five linked McNeel definitions in the roadmap as the long-term
benchmark suite. Keep the existing ConceptAircraft, Fuselage, and Wing as
separate MT files, and preserve the authored MT source as the durable model.

Start with a short implementation audit of the current parser, recipe/IR,
method signatures, evaluator, 3D renderer, and `NodeModeller.jsx`. Confirm
which B1 (variable-thickness pipe) requirements already work and which are
missing. Then implement the smallest coherent B1 vertical slice: ordered
station collection, profiles, executable loft or a clearly identified and
tested geometry-backend spike, useful 3D preview, compact node projection,
and traceability between a generated station, its node, and its MT source.
Do not claim B1 complete if the surface operation is still descriptive only.

Key design constraints:

- No parallel source of truth for canvas edits; source patches must recompile.
- Collection shape, ordering, and matching policy must be explicit.
- Do not create one default visible node for every generated point or scalar.
- Show operation support and evaluation errors honestly.
- Keep KG for discovery/evidence, not as a substitute for the geometry solver.
- Preserve unrelated or user-created changes and inspect the working tree first.
- Test geometry invariants, type/shape validation, graph interaction, and
  source round-tripping in proportion to the scope of code touched.
- Give periodic progress updates, run the relevant tests and UI screenshot
  checks, and leave the dev server running with its URL if frontend changes
  require one.

The baseline `mt-only` changes were committed locally as `ec4605b`. An
attempted push to the configured GitLab remote was blocked by the workspace's
external-publishing review. Do not work around that rejection; first check
current Git status and only retry a remote publication when specifically
authorized and permitted. Do not assume this branch already exists remotely.

At the end, report which of B1's graph, geometry, 3D, provenance, and source
round-trip criteria pass, what remains unsupported, tests run, and the local
commit/branch state. Do not start B2-B5 until B1 is a credible end-to-end
benchmark or I explicitly change the priority.

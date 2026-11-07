# Recent branch verification — 2026-11-07

Branch: `codex/loom-loop-ribs-source-editor`.

This snapshot includes the pending Standard Library and SplineWing changes,
SimpleFuselage and its reusable classes, native arc/thickening and preview work,
node connector/popout fixes, Agent Activity, and the bundled `loom-fuselage`,
`loom-wing`, and `loom-wing-agent` tutorials with their assets and checkpoints.
Local environments, credentials, runtime databases, generated `output/`, and UI
build output remain ignored; run setup/build after pulling.

## Verification

- Production UI build: passed (`cd ui; npm run build`). The existing large
  JavaScript bundle warning remains.
- Frontend unit checks: **59 passed** across `test-agent-activity.mjs`,
  `test-body-connections.mjs`, `test-body-popout-layout.mjs`,
  `test-mt-instance-graph.mjs`, `test-collection-components.mjs`,
  `test-mt-source-editor.mjs`, `test-scene-geometry.mjs`,
  `test-geometry-selection.mjs`, and `test-geometry-multi-selection.mjs`.
- Agent source reference: passed
  (`python tutorials/loom-wing-agent/reference/check_reference.py`).
- Selected backend coverage: **100 of 101 distinct checks passed**, combining
  the initial run with the targeted reruns described below. This is not a claim
  that the complete historical suite passes.

The selected backend modules were `test_wing_tutorial`, `test_arc_thicken`,
`test_deferred_solid_preview`, `test_fuselage_structure`,
`test_local_algorithm_references`, `test_scripted_wing_ribs`, `test_body_layout`,
`test_generic_map_configuration`, `test_parameter_controls`, `test_range_mt`,
`test_standard_library`, `test_standard_library_migration`,
`test_library_structure_contract`, and `test_library_language`, run with
`.venv/Scripts/python.exe -m unittest tests.<module> ...`.

The initial 101-check run had 94 passes, six errors and one failure. Four errors
were sandbox-denied localhost requests. All four passed when rerun with access
to their temporary HTTP servers. Two language checks still assumed redundant
`algorithm.*` prefixes inside the algorithm body: their assertions and invalid
plane fixture now use the actual local-reference syntax. All nine checks in
`tests.test_library_language` passed on rerun; the negative geometry test still
requires the real center/plane mismatch to be rejected.

## Remaining verification limits

- `tests.test_standard_library.StandardLibraryTests.test_bookshelf_spacing_respects_the_reused_leg_height_domain`
  errors with `KeyError: Examples.Engineering.Furniture.Bookshelf`. The legacy
  Bookshelf example is absent from the current model library. It was not
  fabricated or the test skipped to make the suite green.
- Two checks in `ui/test-popout.mjs` and the `ui/test-wing-parameters.mjs`
  browser script could not reach their expected local servers on ports 3033
  and 3032 (`ERR_NETWORK_ACCESS_DENIED`). They are not counted among the 59
  passing frontend unit checks. This run does not establish fresh end-to-end
  browser acceptance for those scripts.
- The complete historical regression suite and live external LLM quality were
  not revalidated in this push. See `STUDENT_RELEASE_VERIFICATION.md` for the
  earlier complete-suite result and its known limitations.

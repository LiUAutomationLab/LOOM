# BIWFixtures acceptance - 21 November 2026

## Passed backend checks

- All three examples compile and evaluate through the native geometry backend.
  Floor: 54 solids / 10 units. Body side: 52 solids / 10 units.
  Rail, including closing panel: 42 solids / 7 units.
- Every emitted solid has valid native topology, closure, positive volume and a
  tessellated preview. Closed pad contact points agree with product-authored
  contact frames, including the side-panel thickness and rotated frames.
- Hole centres classify as outside the product; material outside their rims
  classifies inside. Round pins have the independently calculated cylindrical
  volume and 0.2 mm radial clearance to the holes.
- Floor width/length/elevation, body-side length/roof height and rail length/bend
  changes regenerate contact locations and base bounds without renaming units.
  A separate elevation calculation verifies the floor pedestal height.
- Clamp opening moves the pad and lever; independent overrides affect only the
  named unit. Unknown names and insufficient reach fail MT checks.
- At the nominal closed AND open endpoints, exact native common volumes detect
  no product penetration and no penetration between different named fixture
  units (threshold 1e-9 cubic metres). Connections within a unit are excluded
  from unit-to-unit checking. This is not a swept-motion clearance result.
- Locator selectors offer explicit locator factories, exclude clamp factories
  despite matching structural port types, and reject an incompatible edit.
- Replacing a round locator with a relieved locator changes its native geometry.
  Saving and reopening preserve both the selection and a named clamp override.
- SQLite/KG projection retains the product module, fixture module, typed method
  parameter and contact dependency between the two modules.
- Existing generic map/configuration regressions pass, including the HTTP
  draft/save/reopen test; Standard Library structure/dependency sanity passes.

Evidence: `tests/test_biw_fixtures.py`, `tests/test_generic_map_configuration.py`,
and the structure test in `tests/test_standard_sanity_archive.py`.

## Browser checks

PASS: all three previews and both node views; dragging the floor product node in
both views retains the graph and projects positions into MT diagram annotations;
locator replacement, width change and clamp opening through Configure all pass.
The test explicitly discards only its own unsaved drafts between cases.

The repeatable live test is `ui/test-biw-fixtures.mjs`. Generated screenshots,
capture metadata and the final console result are in `output/biw-fixtures` and
`.mt-cache/fixture-browser-final.log`. It checks mesh counts, both graph views,
node dragging and diagram annotations, method choices, width changes and clamp
opening through actual Configure controls. It does not save production source.

## Not accepted / not implemented

- Production fixture qualification, force balance, clamp sizing and stiffness.
- Locating constraint rank, overconstraint and GD&T/tolerance propagation.
- Sheet deformation, welding distortion or thermal/electrical process analysis.
- Complete clamp swept volumes, load/unload sequence or weld-gun accessibility.
- Automated datum recognition, layout search or simulated-annealing optimization.
- OEM BIW geometry, measured catalogue mechanisms or manufacturing drawings.
- Per-instance expandable Inspector cards: named overrides currently use the
  existing typed record table in Configure; they are source-persisted. Factory
  selectors apply by role, while per-unit overrides control reach/open state.
- Automatic interference validation after every arbitrary edit. The native
  interference checks above are offline tests of the nominal configurations.

## Immediate follow-up

Review the geometry and contact choices in LOOM first. Then define and verify a
locating scheme and add explicit tool/loading keep-out envelopes. Those provide
an engineering basis for layout alternatives and later optimization.

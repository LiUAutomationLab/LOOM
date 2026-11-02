# Readable MT loops and RibFrameCollections

Follow-up: [StraightWallSolid](STRAIGHT_WALL_SOLID_IMPLEMENTATION.md) is now implemented as the second independent project. The status and test counts below describe the preceding frame milestone.

2026-10-27, local branch `codex/grasshopper-benchmarks`. This implements the agreed readable-loop change and the first independent benchmark project. The benchmark suite still contains eight cases. StraightWallSolid and ThreeSectionWingLoft are registered folders only; they have no implemented root MT yet. No commit or push was performed.

## What drives the model

The four new project MT files contain the modelling decisions:

| MT file | Authored work |
|---|---|
| `model_library/User Library/RibFrameCollections/RibFrameCollections.mt` | Six configuration defaults/domains; one Frame instance with explicit bindings |
| `library/Frame.mt` | Ordered positions across the length; one reusable rib declaration in a loop; adjacent span indexing; separate ribs/rails outputs |
| `library/RectangularRib.mt` | Four corner coordinate formulas; four actual PointXYZ and four actual TwoPointLine instances; explicit corner/edge exports |
| `library/ConnectRibs.mt` | Four actual TwoPointLine instances connecting corresponding corners of adjacent ribs |

In this table, helper paths are relative to the new project folder. No helper imports the preserved DescriptorReview model. The original RibFrameRectangles, StraightWall and ThreeSectionWing files remain byte-for-byte unchanged against the captured baseline hashes.

For example, Frame contains:

```mt
let List<Length> positions = [];
for each index in collections.indices.values {
  let Length position = inputs.length * index / (inputs.ribCount - 1);
  append position to positions;
}
```

Its geometry section instantiates RectangularRib for each position, retains the four named corners, and uses `spanIndex` / `spanIndex + 1` to bind ConnectRibs. There is no frame-building or rib-connectivity algorithm selected by project name in Python. The interpreter executes MT statements; PointXYZ and lineBetweenPoints supply generic geometry primitives. `mt_value_evaluator.py` projects the resulting endpoint identities and coordinates to the existing 3D wireframe format. Tests change only saved MT corner formulas and rail bindings and verify that actual geometry moves/rewires.

## Readable Map implementation

`Standard Library/Collections/Map.mt` now uses the accepted form:

```mt
let List<R> results = [];
for each item in collections.itemsInput.value {
  let R result = invoke(inputs.method, item);
  append result to results;
}
```

This allocates an empty typed list, visits the input in order, invokes the configured typed MT adapter once per item, and appends each typed result. Empty input yields empty output. Existing comprehensions remain compatible, and equivalence is tested.

Language rules are implemented in `mt_descriptor.py`, `mt_iteration.py` and `mt_compute.py`: lexical loop variables/local declarations, ordered snapshot iteration, typed append to a locally declared list, no mutation of caller inputs, 4096-item list bound, 200,000-step execution budget and 16-level loop nesting bound. Static validation still checks an empty loop's body. Runtime calls enforce configured MT domains even when caller arguments override defaults.

The Node modeller shows actual MT instances. Map has its real ListInput and ListOutput nodes; it does not invent a Map-internal invocation node for every statement. The implementation panel displays the complete loop and offers **Open loop in MT source**. Scripted loop bodies are edited in source. SQLite/KG records Loop/LoopVariable/Append elements, scoped child modules and ordered bindings; the index version changed so derived indexes rebuild.

## Comparison and acceptance

Both geometry outputs are compared as point-coordinate multisets and undirected endpoint-coordinate edge multisets, not just counts.

| Metric | Preserved original | New project |
|---|---:|---:|
| Seven-rib points / lines | 28 / 52 | 28 / 52, exact geometry match |
| Root authored method calls | 22 | 1 |
| All reachable project-owned authored method calls | 26, including ds helper | 16 across four files |
| Browser root canvas boxes, All geometry, component internals collapsed | 27: five parameters + 22 methods | 7: six parameters + one Frame |
| Recipe methods after legacy expansion | 94 | 1 interpreter entry |
| Interpreter call-trace entries at seven ribs | Not the legacy execution mechanism | 107 |
| Rib count | Seven manually declared ribs | Integer parameter, 2–64 |

The 16-versus-26 comparison includes project helpers; it is a 38.5% reduction in project-owned authored calls. The root canvas reduction also reflects component abstraction and is reported separately. Recipe rows and interpreter trace entries are different representations and are **not** a runtime-work reduction claim. The new project uses eight reachable shared Standard Library definitions, versus four for the original, listed separately in `tests/benchmarks/ribframe_comparison.json`. No evaluation-speed improvement is claimed. Derived traces/geometry still make workspace responses large; incremental evaluation and compact traces remain future performance work.

| MT1 requirement | Result |
|---|---|
| Variable rib count | Pass for 2, 3, 7, 11 and 64; reject fractional/out-of-domain counts |
| Reusable ribs | Pass: one MT-authored RectangularRib declaration inside ordered iteration |
| Named ribs and rails | Pass: explicit List<Line> ports, 4N and 4(N−1) members |
| Correct topology | Pass: closed four-edge ribs, only adjacent corresponding-corner rails, correct endpoint degree, no duplicate edges |
| Member provenance | Pass: stable indexed identities, real helper source path/line, call chain and output list |
| Source round-trip | Pass: draft/saved distinction, save/reopen, exact preview payload, MT-only formula/connectivity changes |
| Rhino/GH numerical equivalence | Not established; the original MT wireframe is the comparison baseline |

This is a structural wireframe. Solid beam sections, full per-rib result records/data trees, arbitrary MT-defined record schemas, geometric drag handles, incremental dependency caching and generic canvas creation of arbitrary loop bodies remain unsupported. None is implied by the displayed line geometry.

## Editing and verification

One browser check exposed Undo sending the entire derived workspace to `/api/library/edit`, exceeding its 2 MB request limit. `ui/src/useModelEditing.js` now sends only `source_path` and `source` for Undo/Redo and raw source edits. Generated geometry and traces are not required by that endpoint. Source remains the durable model.

The source-only HTTP sequence 11 → 7 → 11 → 7 passed against the final running server, with approximately 1.1 KB requests and the expected 44/84 and 28/52 geometry. See `output/ribframe-source-restore-http.json`. The final browser-button Undo/Redo recheck could not be completed because browser automation stopped responding to input after the server/build refresh, including in a fresh tab. The earlier node counts, count edit, 3D frame and edge-provenance observations were captured successfully before that failure. Treat the final Undo/Redo button recheck as an explicit manual check, not a claimed browser pass. Installed MT defaults remain seven ribs and four-metre width; demonstration edits were not saved.

Selected regression suite: **140 tests, 136 passed and four B2–B5 acceptance cases skipped**. UI helper suite: **41 passed**. Production UI build passes with the existing bundle-size warning. Logs are `output/ribframe-readable-loop-regression.log`, `output/ribframe-ui-tests.log` and `output/ribframe-build.log`. This is a selected-suite claim, not a full-repository test claim.

Evidence includes `tests/test_readable_loops.py`, `tests/test_ribframe_collections.py`, `tests/test_authored_map.py`, `tests/test_parameter_controls.py`, `tests/test_b1_geometry.py`, `tests/test_benchmark_baseline.py` and `ui/test-geometry-selection.mjs`. Existing B1 native geometry, ConceptAircraft, typed output/connection and original-model baseline tests are retained. B1 remains an open ruled shell through circular sections; no new solid-pipe or smooth-loft claim is made.

The Collections/Geometry library audit checks 80 definitions with zero errors (`output/ribframe-library-audit.json`). This verifies language consistency and honest runtime classifications; it does not make definition-only geometry executable.

Browser captures: `output/ribframe-original-root-nodes.png`, `output/ribframe-new-root-nodes.png`, `output/ribframe-eleven-3d.png`.

## What to test

1. Reload MT Studio at `http://127.0.0.1:3033/`. Search RibFrameCollections and open its MT file. Node view should have six parameters plus one Frame, exposing only ribs, rails and ribCount.
2. Configure: change ribCount from 7 to 11 and press Enter. 3D should show 44 points and 84 lines. Change width from 4 m to 5 m in the 3D inspector and inspect the updated MT default. Undo/Redo should restore both geometry and source. Undo all demonstration changes before leaving the model.
3. Select an edge in 3D and choose **Open producing MT**. Inspect the actual RectangularRib or ConnectRibs declaration. Their coordinates and endpoint connections should explain the visible geometry.
4. Open Collections/Map. Inspect its readable loop in the implementation panel and raw MT source. Actual nodes remain the typed input/output MT instances. StationProfileMapExample and B1 should continue to evaluate.
5. Save only intentional changes, then reopen to check persistence. Automated save/reopen and connectivity mutation tests use copied libraries, preserving installed comparison models.

## Immediate next step

Build **StraightWallSolid** as the second independent project: MT-authored closed rectangular profile and extrusion intent, generic native-backend extrusion, separate axis/skeleton outputs, valid closed solid and independently measured nominal **2.7 m³** volume. Confirm count/dimension changes and compare authored work with the original wall. Then build ThreeSectionWingLoft with real section curves, skin patches and explicit mirroring. B2–B5 remain separate pending benchmarks.

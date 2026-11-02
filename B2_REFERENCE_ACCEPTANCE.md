# B2 reference acceptance: prepared, awaiting actual Grasshopper captures

The three B2 cases are fixed, exported from the real MT/Open CASCADE evaluation,
and independently checked. **B2 is not yet accepted against Grasshopper.** The
user confirmed that no Rhino installation is available. No GH geometry export
has been fabricated or inferred from the MT output or tutorial equations.

The current machine-readable decision is
`tests/benchmarks/reference/b2/acceptance.json`; its human-readable counterpart
is `tests/benchmarks/reference/b2/acceptance.md`.

Verification: **63 distinct targeted Python checks passed**, including 18 new
reference-harness tests. The 18 tests were rerun after the final export metadata
and segment-measurement updates. Evidence is in
`output/b2-reference-verification.json`, `output/b2-reference-regression.log`
and `output/b2-reference-tests.log`. The portable ZIP is
`output/b2-grasshopper-capture.zip`. These checks do not establish that the
unexecuted Rhino host adapter works in Rhino.

| Case | runCount | Baseline length | Height | Joint radius | Native joints | Ordered beam segments |
|---|---:|---:|---:|---:|---:|---:|
| Small | 2 | 3 m | 0.8 m | 0.03 m | 5 | 7 |
| Nominal | 8 | 8 m | 2 m | 0.08 m | 17 | 31 |
| Larger | 24 | 18 m | 3.5 m | 0.12 m | 49 | 95 |

Each case has three named native polylines: bottom, top and web. The baseline
is the straight line from `(0,0,0)` to `(length,0,0)`. A run means two division
intervals. These same four inputs are supplied to the official GH document by
the prepared capture adapter. The host execution has not yet been verified.

## What is saved and tested

- `tests/benchmarks/reference/b2/cases.json`: cases, units, declared order policy
  and numerical tolerances, fixed before GH capture.
- `tests/benchmarks/reference/b2/mt/*.mt`: exact source drafts used for the three
  evaluations. They are test snapshots, not new authoring projects.
- `tests/benchmarks/reference/b2/mt/*.json`: actual evaluated joint coordinates,
  native polylines with point order and joint-index connectivity, lengths,
  individual bounds, solid radii/area/volume/validity/closure, aggregate bounds
  and totals. Source and reached-dependency hashes identify the MT implementation.
  Segment lengths are measured from the actual straight-polyline vertices;
  their sum is checked against each kernel's native total curve length.
- `benchmark_b2_reference.py`: exporter, strict ordered comparison, reference
  import and acceptance runner. It measures evaluated geometry; it does not
  construct the truss.
- `tests/test_b2_reference_acceptance.py`: tests actual MT measurements and
  rejection of reordered topology, incompatible units/cases, measurement
  changes, invalid solids, ambiguous connectivity and synthetic references.
  Tests also prove that missing GH data produces a nonzero CLI exit and cannot
  advance the acceptance queue. Synthetic test probes never become GH fixtures.

Independent local checks verify six criteria for each case: joint coordinates
and order, beam connectivity/order, native lengths, native joint measurements,
baseline endpoints and native bounds. All currently pass. The five GH comparison
criteria remain **PENDING**, so the overall result is
`NOT_ACCEPTED_MISSING_GH_REFERENCE`.

The comparator preserves point, joint and segment order. It compares counts and
indices exactly and uses the declared dimensional tolerances for measurements:
coordinates/lengths 1e-6 m, area 1e-8 m², volume 1e-10 m³, relative tolerance 1e-7.
It does not compare meshes triangle-for-triangle across different kernels.

## Official reference and component mapping

The reference is McNeel's [Simple truss tutorial](https://developer.rhino3d.com/guides/grasshopper/gh-algorithms-and-data-structures/data-structures/)
and [official GH definition](https://developer.rhino3d.com/guides/grasshopper/gh-algorithms-and-data-structures/data-structures/Tutorial-2-5-3-Simple-truss.gh).
The downloaded definition is pinned to SHA-256
`8ae74f32a97bb1523476f6bf4581eaba8cb54b9b31617a6229b67a52b192b7e5`.
It remains an ignored external reference artifact under `output`, not a
vendored modelling source.

`grasshopper_adapter.json` identifies the actual input Line and three numeric
Panels, each named PolyLine component, Weave and Sphere components, and the
combined curve output by their instance GUIDs. The source file contains both
exercise inputs and solution inputs; the adapter targets the connected solution
inputs. `source_inspection.json` records the static metadata that established
these mappings. It explicitly states **GH executed = false** and contains no
geometry measurements.

One semantic difference is explicit: the final GH Curve parameter connects its
named beams in **top/web/bottom** order; MT's public contract is
**bottom/top/web**. The adapter reads the named components in the MT contract
order and preserves the raw GH combined output separately. This is a documented
role mapping, not sorting geometry to make it pass. Web points and joint order
are never reordered. The real GH Weave order is still to be captured; any
difference will fail the comparison.

## Capture when Rhino becomes available

The prepared portable folder is `output/grasshopper-reference`. It contains the
verified official GH file, capture script, shared measurement serialization,
case specification, component adapter, a relative-path `capture-config.json`
and `README.txt`. It needs no MT Studio or Open CASCADE installation on the
Rhino host.

1. Open Rhino 8 and Grasshopper. Use a new Rhino document in metres, with
   absolute tolerance **0.000001 m**. Existing document units will not be changed
   by the script.
2. In Rhino's Python 3 ScriptEditor, run
   `tools/benchmarks/capture_b2_grasshopper.py` from the prepared folder and
   select its `capture-config.json`.
3. The script opens a private copy of the official document for each case,
   changes its real inputs, solves it and measures actual outputs using
   RhinoCommon. It records the actual Rhino/GH versions, document settings,
   branch paths, raw combined beam order, definition/adapter/script hashes and
   capture time. It never constructs the truss or substitutes analytic values.
4. Return `exports/small.json`, `exports/nominal.json` and `exports/larger.json`
   to this repository and import them:

```powershell
.venv/Scripts/python.exe -B benchmark_b2_reference.py --import-gh C:\path\to\exports
```

The full incoming set is checked before copying any files into
`tests/benchmarks/reference/b2/gh`. Existing GH captures are never overwritten.
A genuine geometric mismatch is retained and reported as FAIL, with exact paths
and values. Invalid provenance or synthetic data is rejected. The Rhino host
adapter is **prepared but unexecuted**; API/host compatibility must be verified
on the first real capture.

To regenerate MT measurements and the acceptance record:

```powershell
.venv/Scripts/python.exe -B benchmark_b2_reference.py
```

Exit code **0** means accepted, **1** means failed local/reference checks, and
**2** means GH references are still missing. A missing reference is never
silently skipped or treated as a pass.

## Follow-on sequence

`tests/benchmarks/reference/sequence.json` records B2 → B3 → B4 → B5. B3 remains
`WAITING_FOR_B2_ACCEPTANCE`. After B2 passes actual GH comparison, establish
matching cases and captures for B3's nested truss branches/cross-links, then B4's
panel addresses/boundaries/native areas, then B5's UV/normals/offset pattern and
native interpolation geometry. No later benchmark is promoted by MT-only tests.

B1's smooth-loft gap stays a separate capability task. Its current open ruled
shell is not relabelled a smooth loft and does not block the B2 reference work.

No modelling library files were modified for this acceptance work. Geometry
intent remains in the existing MT definitions; this delivery adds measurements,
comparison infrastructure and an explicit acceptance gate.

# Wing/rib preview meshing — 2026-11-06

The MT source still specifies the wing, both rib-cutting planes, both generic
`ClipSolidByPlane` instances, the loop, parameters and output visibility. This
change adds no modelling intent to Python and changes no MT library definition.

## Implementation

- `geometry_mesh.solid_mesh` separates exact validation/measurements/BREP from
  `tessellate_solid`. Intermediate results remain valid, closed native solids;
  bounds, area, volume and face counts are still calculated and checked.
- `geometry_plane_clip.clip_solid_by_plane` can omit preview triangles. Its
  direct Python API remains eager by default, preserving existing callers.
- `mt_compute.ComputeRuntime` requests deferred previews for generic plane
  cuts, then materializes exported solids at the outer MT-call boundary. This
  includes nested solid lists and intermediate solids explicitly exported by
  the author. Deferred trace entries say `preview_status: deferred`; the public
  call's trace contains the actual completed mesh counts.
- The bounded MT call cache distinguishes eager/deferred and public/internal
  calls. Successful public results retain their meshes, so repeating an
  unchanged request does not remesh. Inputs, aliases, visibility and provenance
  retain their existing contracts. No native shape handle is serialized.

This is deliberately a first step: other solid/surface producers still use
their existing meshing behavior. Public outputs are meshed even when initially
hidden, keeping their complete geometry available to existing consumers.

## Measurement

Run from the repository with its virtual environment:

```powershell
.\.venv\Scripts\python.exe -B benchmark_wing_preview.py --compare --repeat 3 --output output/wing-preview-comparison.json
```

The script alternates eager reference and deferred execution of identical
`WingWithRibsScripted` source and parameters. Native imports and the unchanged
wing are warmed; MT call reuse is disabled. Times include workspace evaluation,
not browser drawing. No regression suite was running during the recorded final
comparison. Timing varies with machine load; three samples give a local
indication, not a general performance guarantee.

| Ribs | Eager median | Deferred median | Evaluation reduction | Meshing operations |
|---|---:|---:|---:|---:|
| 6 | 1.209 s | 1.180 s | 2.4% | 13 → 7 |
| 12 | 2.128 s | 1.922 s | 9.7% | 25 → 13 |

There are still 12 and 24 actual plane intersections, respectively. Exported
mesh counts remain 7 and 13 (including the initially hidden wing), with the
same 3,732 and 5,054 triangles. All recorded solid measurements match exactly.
Compact shared-JSON payloads remain approximately 3.18 and 3.93 MB: this change
does not solve payload size. Native cutting, validation and measurements remain
the main backend work. The earlier cProfile-instrumented exploratory timings
included substantial profiler overhead; the table uses direct elapsed timings.

## Verification

`tests/test_deferred_solid_preview.py` verifies:

- Two real MT-defined cuts produce the same final native solid and triangles
  as eager evaluation, with one final tessellation instead of two.
- Direct backend compatibility and continued exact-solid use between cuts.
- Explicitly exported intermediate solids, nested solid lists, visibility and
  input immutability.
- Warm public-cache mesh reuse and eager/deferred cache isolation.
- Invalid intersections fail without producing preview triangles.

The focused regression command covers both scripted and Collections.Loop ribs,
source save/reopen, parameter edits, native closure/measurements, MT execution,
call-cache invalidation, visibility and diagram annotations:

```powershell
.\.venv\Scripts\python.exe -B -m unittest tests.test_deferred_solid_preview tests.test_scripted_wing_ribs tests.test_loop_ribs_inputs tests.test_wing_rib_visibility tests.test_closed_surface_solid tests.test_mt_compute tests.test_selective_updates tests.test_spline_wing tests.test_body_layout
```

The frontend preview and GPU-buffer reconciliation tests also pass:

```powershell
cd ui
node --test test-scene-geometry.mjs test-preview-outputs.mjs
```

A broader run encountered the existing source-migration snapshot test failure
in `test_direct_modules_performance`: 38 subcases differ from its older fixture,
including `value`→`input` and deprecated Map definitions. The identical 38
failures were reproduced using the original HEAD versions of all three changed
runtime/backend files in an isolated temporary import directory. This unrelated
fixture was not rewritten to make the suite appear green.

Live browser verification on the updated server: six visible ribs regenerated
to eight through the 3D parameter editor, then Undo restored six. The camera
position stayed exactly unchanged. No test parameter changes were saved.
Screenshot: `output/wing-preview-deferred.png`. Browser frame time and total
interaction latency were not benchmarked.

## User check and next work

Open `SplineWing/WingWithRibsScripted` or `WingWithRibs`, then 3D. Change
`ribCount`, `ribThickness` and `span`; verify the correct geometry and Undo.
The running backend must use these updated Python files.

Next, retain the 3D renderer/scene across tab changes so opening 3D does not
recreate GPU resources. For further parameter-update improvements, instrument
BREP decoding, exact intersection and validation separately before choosing the
next kernel optimization. Neither change is included here.

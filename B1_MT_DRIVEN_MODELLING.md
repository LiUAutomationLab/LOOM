# B1 correction: modelling intent in MT

**Superseded authoring syntax:** the subsequent
[common-language correction](MT_LIBRARY_LANGUAGE_AUDIT.md) removes the `compute`
wrapper, makes CircularSection a normal editable three-method composition, and
normalizes every Collections/Geometry method. The report below records the
preceding revision; its compute snippets are historical.

2026-10-26, branch `codex/grasshopper-benchmarks`, correcting the implementation
published as `59673e2`.

## What changed

The dedicated Python implementations of `linearStations`, `stationPairs`,
`sortStations` and `circularSections` have been removed. Their behaviour is now
authored as MT expressions and calls to MT definitions. No class name selects a
B1 factory in Python. No canvas data is saved as a separate model.

Python still implements the MT interpreter, primitive operation semantics,
Open CASCADE calls, validation and display sampling. Those are execution and
translation responsibilities. B1's formulas, list matching, record assembly,
sort key, section coordinates, normals and component wiring are in MT.

| Intent | Authoritative file/declaration |
|---|---|
| B1 controls and public outputs | `User Library/GrasshopperBenchmarks/library/VariablePipe.mt` |
| Station distribution and radius law | `Standard Library/Collections/LinearStations.mt`, `positions` and `radii` expressions |
| Matching, identity and station normal | `Standard Library/Collections/StationPairs.mt`, `zipStrict` and record comprehension |
| Ordering and duplicate rejection | `Standard Library/Collections/SortStations.mt`, `sortBy` and `check distinct` |
| Repetition of a reusable MT | `Standard Library/Geometry/05Profiles/CircularSections.mt`, `map CircularSection` |
| One section's construction | `Standard Library/Geometry/05Profiles/CircularSection.mt`, calls to existing PointXYZ, PlaneThroughPointNormal and CircleProfile |
| Open versus solid, ruled versus smooth choice | `Standard Library/Geometry/07Operations/LoftSurface.mt`, explicit `arguments` |

The default station/radius law is now visible code:

```mt
let List<Integer> indices = range(inputs.count);
let List<Real> fractions = [i / (inputs.count - 1) for i in indices];
let List<Length> positions = [inputs.length * t for t in fractions];
let List<Length> radii = [inputs.radius * (1 + inputs.variation * sin(360 deg * t)) for t in fractions];
```

The section collection has no authored `GeometryCollection result` and no
`operation circularSections`. Its public output is explicit:

```mt
methodSignature {
  value List<Station> stations;
  output List<Profile> profiles source geometry.profiles;
}
geometry {
  frame CoordinateFrame localFrame {
    translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1];
  }
  compute {
    map Geometry.Profiles.CircularSection sections over inputs.stations as station {
      position = station.position;
      radius = station.radius;
      nx = station.normal[0]; ny = station.normal[1]; nz = station.normal[2];
    };
    let List<Profile> profiles = [section.profile for section in sections];
  }
}
```

`CircularSection.mt` constructs each section explicitly:

```mt
module Geometry.Points.PointXYZ center { x = inputs.position; y = 0 m; z = 0 m; };
module Geometry.Planes.PlaneThroughPointNormal plane {
  point = center.point; nx = inputs.nx; ny = inputs.ny; nz = inputs.nz;
};
module Geometry.Profiles.CircleProfile circle {
  centerPoint = center.point; plane = plane.plane; radius = inputs.radius;
};
```

Those are the existing low-level MT classes. The new interpreter can call them
inside mapped MT composition. It does not synthesize a section in a special
`CircularSections` branch. The old recipe compatibility assembly `mtOutputs`
remains compiler-generated and private; it is absent from authored compute MT.

## Execution and persistence

```text
saved MT files -> scoped catalogue / parsed compute AST
              -> VariablePipe's source-authored stage connections
              -> generic expressions / ordered map / MT method calls
              -> resolved point, plane and circle records
              -> MT-selected kernel loft -> BRep validation / mesh
              -> Three.js display and linked selection

unsaved selected-file draft -> temporary catalogue override -> same execution
saved dependency edits      -> new catalogue on caller reload -> same execution
graph connection edit      -> MT source projection -> compile / validate again
```

An unsaved edit to a dependency is local to that selected file's preview.
Save it, then reload B1 to evaluate the caller against the changed definition.
Generated mapped instances, their resolved inputs and geometry are derived;
they are not a second saved source of modelling intent.

The compact system view still has one VariablePipe and four controls. Expanding
it shows five stages. The Node inspector's **MT evaluation** disclosure lists
actual nested/mapped calls, resolved inputs, defining file and calling line.
Generated profiles include the actual mapped source item and an MT call chain.
Existing profile selection, output inspection, connection edits, undo and
source projection remain on the existing source-backed path.

## Independent evidence that MT drives the model

`tests/test_mt_compute.py` changes MT source without changing Python:

- Replace `sin(360 deg * t)` with `t`: section radii follow a linear taper and
  native area agrees with an independent frustum calculation.
- Replace `length * t` with `length * t * t`: actual kernel cross-sections move
  to the new quadratic positions.
- Change the single-section PointXYZ bindings to add Y/Z offsets: mesh bounds
  move by those offsets.
- Change the section coordinate bindings and station normals to the Z axis:
  the same backend produces the rotated model. The old +X-only backend rule is
  gone.
- Change the radius binding inside the map: every mapped circle changes.
- Change the MT `ruled` argument: the kernel receives the changed loft mode.
- Use the same language to map the existing PointOffset MT in an unrelated
  four-point model: independently checked point coordinates and call counts
  pass. No new model-specific Python branch is added.
- Save the changed radius-law MT dependency, reload B1 with a fresh catalogue,
  and check the new geometry and exact saved source, including line endings.

Tests also reject mismatched zip lengths, incompatible units, missing symbols,
out-of-range indices, excessive lists, recursion, missing classes, duplicate
positions and invalid geometry. MT diagnostics include the source file/line.

The nominal native proof remains an open ruled shell with 12 sections / 11
faces, area 31.483704719924475 m², 4,407 mesh vertices and 6,804 triangles.
`verify_b1.py` exports and reloads a valid native BRep. These are kernel and
analytic invariants, not measurements captured from Rhino/GH.

## Language boundary and remaining work

This is a bounded MT language extension, not arbitrary Python execution:

- `compute` supports typed `let`, records, list comprehensions, `module` calls,
  ordered `map` calls and boolean `check` expressions.
- General functions currently include `range`, `enumerate`, `zipStrict`,
  `sortBy`, `distinct`, `count`, `sin` and `cos`. Trigonometric arguments carry
  Angle units. No implicit list broadcast, truncation or repeat-last occurs.
- Lists are bounded to 4,096 items, evaluation to 200,000 steps and call depth
  to 12. The current native loft remains bounded to 2–64 circular profiles.
- The compute primitive-call bridge currently implements PointXYZ, PointOffset,
  PlaneThroughPointNormal, CircleProfile and ScaleLength. Unsupported operations
  fail explicitly. LoftSurface remains an ordinary kernel recipe stage.
- Numeric and Point/Plane/Profile/Station record contracts are checked. This
  does not yet introduce user-defined record schemas or arbitrary nested trees.
- Compute definitions currently require identity local frames and express
  geometry through method inputs. Nonidentity frames and additional geometry
  declarations outside the compute block are rejected, rather than ignored.
- The loft consumes supplied circle centers/normals/radii in supplied order;
  it does not choose station spacing, sort sections, choose radii or enforce a
  world axis. General self-intersection/seam quality guarantees are not claimed.
- B1 defaults to an open ruled shell. Its name does not imply a hollow solid
  with material wall thickness. Smooth-mode selection has a validity smoke test;
  broad smooth/solid geometry acceptance and numerical GH comparison remain.
- The Node inspector can inspect mapped calls. Editing compute expressions,
  map bodies or low-level construction is currently done in MT Source, not by
  individually rewiring generated instances on the canvas. Automatic extraction
  of typed collection graphs remains unsupported.
- This change does not implement B2–B5 or the major proposed upgrades to the
  three existing MT benchmarks. Their previous baselines are retained.

## Reviewer check

1. Open B1 in Studio and inspect the expanded stages and MT evaluation calls.
2. Open LinearStations.mt; change only the radius or spacing expression, save,
   then reload B1. Inspect the changed sections and surface.
3. Open CircularSection.mt; change only a PointXYZ coordinate or radius binding,
   save, then reload B1. The primitive call inputs and geometry should agree.
4. Restore the desired MT definition and reload. No Python edit or canvas state
   reset is required.

## Verification results

- Focused backend run: **64 cases, 60 passed, four intentional B2–B5 skips**.
  Modules: `test_mt_compute`, `test_b1_geometry`, `test_named_outputs`,
  `test_recipe_contract`, `test_concept_aircraft`, `test_benchmark_baseline`,
  and the existing rib-rail extraction API case. This covers native geometry,
  source-only changes, public ports, graph/source projection, save/reload,
  expanded-instance reconnection and existing model compatibility.
- Frontend port/projection/selection tests: **26 passed**. Production Vite build
  passed; the existing upstream `use client` and bundle-size warnings remain.
- Additional regression run: **92 cases, four failures and 17 errors** across
  descriptor, composite, source-authoring, knowledge and standard-library tests.
  All 21 failure/error case names occur in the recorded earlier broad run. They
  include absent old example files, stale library-count/geometry-count checks
  and the earlier local-frame constraint failure. This is not an all-green
  suite; no new complete-suite pass is claimed.
- `verify_b1.py`: valid nominal shell, independent area agreement, native BRep
  export/reload. `git diff --check` passed.
- Browser: compact component/expanded stages, public list ports, actual mapped
  point/plane/circle calls and defining/calling source locations, desktop mesh,
  station count 7 → 12, generated station inspection and mobile framing were
  checked. Mobile viewport: 390 px, preview canvas 354 × 451 px, no alerts.

Logs and screenshots are local ignored artifacts under `output/`, including
`b1-mt-compute-focused-final.log`, `b1-mt-compute-ui.log`,
`b1-mt-compute-regressions.log`, `b1-mt-compute-build-final.log`,
`b1-mt-compute-trace.png`, `b1-mt-compute-surface.png` and
`b1-mt-compute-mobile.png`.

| B1 criterion | Current result |
|---|---|
| Modelling laws/composition in MT | Pass for the implemented circular-section slice; MT-only mutation tests affect native geometry |
| Explicit public outputs and typed connections | Pass; no authored dummy geometry result in compute classes |
| Ordered pairing/sorting | Pass; strict zip, complete paired records and explicit MT sort/check |
| Reusable low-level section construction | Pass; mapped calls to existing point, plane and circle MTs |
| Executable loft | Pass for the default open ruled circular-profile shell, with native validation and section/area checks |
| 3D preview and station selection | Pass for this slice, including count changes and desktop/mobile framing |
| Provenance | Pass for caller source links, list indices, mapped inputs, defining MT call chain and inspector trace |
| Durable source round-trip | Pass for tested parameter/connection edits and dependency save/reload |
| Canvas editing of arbitrary compute/map bodies | Unsupported; edit these definitions in MT Source |
| Numerical comparison with the GH reference | Pending |

The immediate review step is to edit the MT laws/construction using the
reviewer checks above. After that review, capture controlled GH reference
measurements before calling B1 equivalent to the Grasshopper example. Broader
primitive-call coverage and mapped-instance canvas authoring remain separate
work; B2–B5 have not been started.

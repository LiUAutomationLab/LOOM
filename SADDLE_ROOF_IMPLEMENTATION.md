# Saddle roof: MT-driven space frame and diagrid demonstrations

2026-10-30, local `codex/grasshopper-benchmarks`.

The new **SaddleRoof** project contains two executable demonstrations inspired
by the [UVA roof workshop](https://web.arch.virginia.edu/arch541/Handouts/whshops2025/rhino/workshop13.html).
They create genuine native surfaces and separate closed solid circular members.
The workshop's complete offset-rib, rounded-pipe and manual trimming workflow
is not implemented. No Rhino/LunchBox/Pufferfish equivalence is claimed.

| Model | Actual top-level MT calls | Default result |
|---|---:|---|
| [SaddleRoof.mt](<C:/Users/mehta77/Downloads/cadagent_mt_only/model_library/User Library/SaddleRoof/SaddleRoof.mt>) | 4 | Native saddle face, 40 upper members, 24 lower members, 64 webs, 4 ground columns |
| [SaddleDiagrid.mt](<C:/Users/mehta77/Downloads/cadagent_mt_only/model_library/User Library/SaddleRoof/SaddleDiagrid.mt>) | 4 | Native saddle face, 16 diagonal members, 13 ground columns; phase 1 changes the retained nodes and produces 12 columns |

The labelled class input/output boundaries are not module instances. Scripted
checks remain inspectable in the scripted statements and Implementation view;
they no longer appear as invented component cards in Modelling view.

## Where the modelling intent lives

Both project roots use explicit `methodSignature`, `configuration`, and one
`algorithm` with direct module declarations. All 13 reusable additions are in
the Standard Library, in the appropriate Collections or Geometry folders.
The exact file list and capability boundary are recorded in
`tests/benchmarks/saddle_roof_demonstration.json`.

| Standard Library folder | MT definitions | Responsibility |
|---|---|---|
| Collections/Grids | CellCorners, CornerItems | Rectangular cell addresses, four ordered cell corners, outer corners |
| Geometry/Surfaces | SaddleSurface, SampleCellCenters | Four-corner elevation law; normalized UV cell-centre traversal and matched normals |
| Geometry/Curves | GridEdges, VerticalLinesToElevation | Once-only grid edges; actual column endpoints at groundZ |
| Geometry/Solids | Cylinder, CylindersAlongLines | Generic kernel contract; ordered instantiation with a shared physical radius |
| Geometry/Assembly | PyramidalCellWeb, SpaceFrameBetweenSurfaces, SolidSpaceFrame, SupportColumns, DiagridOnSurface | Connectivity, member families, support selection, parity and component composition |

`geometry_curves_solids.py` adds only a generic native **flat-capped cylinder**
on a supplied oriented Line and radius. It does not contain roof, grid, cell,
diagrid, station, support-selection or saddle laws. The interpreter and native
contract tables route that operation like the existing Sphere primitive.

The renderer displays kernel triangles; it does not generate the roof members.
Saving persists MT source and optional MT diagram annotations. Meshes, API
projections and SQLite records remain derived data.

## Explicit space-frame topology

For `u` and `v` division counts:

- The upper surface has `(u+1) × (v+1)` boundary-inclusive UV nodes.
- The lower surface has `u × v` nodes sampled at cell centres.
- Upper edges connect adjacent rows and columns: `2uv + u + v` members.
- Lower edges connect adjacent cell-centre rows and columns: `2uv - u - v` members.
- Each lower node connects to its four upper cell corners, in **00,10,01,11**
  order. Cells traverse row-major, producing `4uv` web members.
- Four upper outer corners feed SupportColumns. MT constructs each lower
  endpoint directly at `groundZ`; no baked/manual trim is required.

Total frame members are `8uv`, plus four columns. Defaults are 4×4 divisions,
20×20 m plan dimensions, 8 m low-corner elevation, 4 m saddle rise, 2 m separation
to a flat lower surface, 0.08 m member radius and 0.18 m column radius.

Both 8×8 and the declared upper bound of 12×12 divisions are tested. At 8×8,
the result is **512 frame members + 4 columns + 1 native roof face**. Counts are
division intervals, not point counts. Increasing counts creates real members,
without adding one authored module declaration per member to the root model.

The lower surface can have its own rise. Root checks require the layer separation
to exceed that rise and keep the lower layer above the selected ground elevation.
This provides separation for the root's aligned bilinear surfaces; it does not
implement a general surface-intersection solver for arbitrary callers.

## Diagrid topology

DiagridOnSurface retains nodes where `(row + column + phase) % 2 == 0` and
constructs one of the two diagonals in every UV cell. It exports the actual
connected nodes and their grid addresses. The same nodes feed the columns.
Phase changes the chosen parity and axes in MT, rather than merely changing
the preview. The declared pattern has not been compared with LunchBox's toggle.

## Native geometry and inspector

Cylinder constructs a native Open CASCADE solid for vertical, horizontal,
inclined and downward axes. Tests inspect the actual solid and analytic cylinder
surface, three faces, axis direction, positive volume, area, closure and tight
bounds. Independent checks use `πr²L` and `2πr(L+r)`.

The 3D inspector now identifies flat-capped cylinders and displays their radius,
axis endpoints, length, area, volume, native backend and MT provenance. Member
families and columns can be hidden independently. A sum of member volumes is
not the volume of a fused assembly; overlaps at connections remain present.

## Source and graph proof

Verification includes the 85-test final Python regression set, the seven
benchmark baseline checks from the earlier combined run, and the later 12×12
upper-bound recheck. All pass. There are **92 distinct targeted Python checks**
and **81 UI helper checks**; the production UI build passes with its existing
bundle-size warning. The Collections/Geometry audit covers 146 MTs with zero
errors; all 163 Standard Library sources validate as canonical. This is the
relevant regression set, not a claim that the entire historical suite is green.

Evidence: `output/saddle-roof-final-tests.log`,
`output/saddle-roof-regression.log`, `output/saddle-roof-upper-bound-test.log`,
`output/saddle-roof-ui-tests.log`, `output/saddle-roof-ui-build.log` and
`output/saddle-roof-language-audit.json`.

Automated tests change only PyramidalCellWeb MT connections and SaddleSurface MT
corner laws, then verify changed native endpoints, bounds and volumes. They also
change instance bindings, save/reopen configuration and diagram positions, and
reject stale saves. Native-backend absence produces an error and no fabricated
preview. The HTTP test sends about 3 KB of source, rather than reposting meshes.

In Studio, a node drag was verified to add an actual `annotation { diagram {
place "body:algorithm.frame" ... } }` to the MT draft. Undo removed the temporary
layout edit. Raising the saddle from 4 m to 6 m retained selection of web member
7 while changing its native axis length from approximately 5.3385 m to 6.1237 m.
Those demonstration edits were undone without saving.

Browser verification also hid and restored all 64 webs independently and changed
the diagrid phase from 0 to 1: connected nodes and columns changed 13→12 and
native preview results changed 30→29. Undo restored phase 0 and 13 columns.

![Native MT space frame](C:/Users/mehta77/Downloads/cadagent_mt_only/output/saddle-roof-native-preview.png)
![Four actual MT component nodes](C:/Users/mehta77/Downloads/cadagent_mt_only/output/saddle-roof-node-graph.png)
![Native MT diagrid and columns](C:/Users/mehta77/Downloads/cadagent_mt_only/output/saddle-diagrid-native-preview.png)

## Efficiency evidence

`benchmark_saddle_roof.py` measures local evaluation and lossless transport. The
recorded run reports:

| Divisions | Solids | Workspace with empty call-reuse cache | Workspace with warm call reuse | Gzip workspace payload |
|---|---:|---:|---:|---:|
| 4×4 | 132 | 1.97 s | 0.42 s | 0.37 MB |
| 8×8 | 516 | 3.83 s | 1.45 s | 1.13 MB |

These are local measurements, not end-to-end UI latency or a Rhino performance
comparison. Native operation caches can already contain some shapes. Sharing
and gzip cost another roughly 0.26–0.89 s in that run; expanded shared JSON is
about 9.3 MB / 32.8 MB. Geometry and trace are exactly equal on warm reuse.
This establishes a usable bounded demonstration, not unlimited roof scale.

## What to check

At `http://127.0.0.1:3033/`, search **SaddleRoof**:

1. Open SaddleRoof in Node modeller. Expect four actual MT instances: upper,
   lower, frame and supports, plus declared class boundaries. Open frame's MT
   definition to inspect the reusable frame and member generators.
2. In 3D, toggle upperMembers, lowerMembers, webMembers and columns separately.
   Select a web member and inspect its physical axis, radius, volume and source.
3. Change rise, layerDepth, U/V divisions or memberRadius in Configure or 3D.
   Native geometry must update. Undo restores the source and previous geometry.
4. Move a node, inspect the resulting MT diagram annotation, then save/reload an
   intentional layout edit. No separate canvas model is saved.
5. Open SaddleDiagrid. Change phase 0→1: nodes/columns change 13→12 at the default
   4×4 grid, and the diagonals change. Restore 0 or save an intentional change.

## Acceptance and next steps

The existing 184 modelling files remain byte-identical to the checkpoint taken
before this work. The library now contains 13 new Standard MTs and two new User
MTs. SaddleRoof is explicitly a **demonstration project** and is protected from
the old-project archive command. The active reference benchmark set remains
**B1–B5**. B2's actual GH comparison is still pending because Rhino is unavailable;
its acceptance record and captured-reference gate are not bypassed.

Remaining capabilities include rounded caps, hollow sections, curved sweeps,
fused/engineered connections, general surface offset/thickening, rib solids and
perimeter details, general trimming/Booleans, imported-surface sampling, and
structural analysis. B1 smooth loft remains separate.

The immediate next step is user review of the two MT-driven demonstrations.
After that, a useful next bounded addition is prismatic diagrid ribs and
perimeter members, followed by deliberate connection/intersection handling.
Those are further geometry capabilities, not changes to the MT language layout.

# Local-reference consistency audit — 2026-11-06

Scope: all 180 Standard Library MT files and all seven MT files in
`User Library/SplineWing`, including its `library` folder. Other User Library
projects and archived examples were not rewritten by this cleanup.

## Rule

Inside `algorithm`, prefer local references and enclosing lexical scope:

```mt
check inputs.ribThickness < stationSpacing;
for each ribIndex in range(inputs.ribCount) {
  let Length station = -(ribIndex + 1) * stationSpacing;
  module SplineWing.library.Rib rib;
  rib.wing = wing.solid;
  rib.station = station;
  rib.thickness = inputs.ribThickness;
  append rib.solid to ribs;
  append station to stations;
}
```

Outside that body, public mappings remain explicit:

```mt
output Solid wing source algorithm.wing.solid;
output List<Solid> ribs source algorithm.ribs;
```

`inputs.*`, `outputs.*`, class paths, configuration mappings and full diagram
node IDs retain their distinct meanings. Explicit root qualification remains
supported and necessary when a local declaration shadows a root name. It is
not removed in that case. Local references already work in the parser,
dependency scheduler, type checker and evaluator; no new execution semantics
were required.

## Changes

82 redundant prefixes were removed from 26 MT files:

| Area | Files changed | Prefixes removed |
|---|---:|---:|
| Standard Library | 21 | 70 |
| SplineWing and its library | 5 | 12 |

The project changes are SplineWing, WingWithRibs, WingWithRibsScripted, HalfWing
and RibFromStationThickness. Rib and WingWithRib already followed the convention.

Standard Library changes cover AffineIntegers, CountItems, IndexSequence,
LinearStations, DispatchPattern, Loop, LoopStationsToProfiles, the deprecated
MapStationsToProfiles compatibility adapter, SinusoidalFactor, Range, WeaveGrid,
ConnectPointPairs, DivideLine, LineAlongX, PolylineSegments, CircularSection,
CircularSections, RectangleProfile2, PrismaticSkeleton, SpaceFrameBetweenSurfaces
and RectangularPatch. All files stay in their existing libraries.

The SplineWing README now shows the same source spelling. The current contract
had an additional stale paragraph prescribing a separate `components` block and
old library counts; it now describes direct `module` declarations in `algorithm`
and clearly separates older historical checkpoints. Source-hash inventories
were regenerated.

## Evidence and safeguards

`mt_reference_style.local_algorithm_source` proposes only prefix deletions in
the actual algorithm section. Each individual deletion is accepted only if the
entire lowered definition tree remains identical, excluding source locations.
This comparison preserves statements, lexical resolution, operation bindings,
public signatures, defaults and modelling intent. Strings, comments, annotations
and public source mappings are untouched. A comment embedded in a qualified
reference is preserved too.

Before/after workspace comparisons for all seven SplineWing MTs preserve exact
geometry, public results, error state for required caller bindings and stored
diagram positions, excluding source-location metadata. All 180 Standard Library
files remain canonical, and the full catalogue has zero compilation problems.

New regression tests in `tests/test_local_algorithm_references.py` cover nested
loops/branches, forward component wiring, list accumulation, loop and
comprehension shadowing, explicit root disambiguation, strings/comments, CRLF,
public mappings and diagram annotations. A guard checks all 187 audited files
for future redundant qualifiers and validates their library structure.

36 focused tests pass across local references, Range, generic Loop
configuration and parameter editing, including HTTP draft/save/reopen. The
70-test SplineWing/benchmark group passed 69 tests in the initial sandbox run;
its one HTTP test was blocked by loopback permissions and passed when rerun
with local HTTP access. The named-output HTTP round-trip also passed separately.

The wider library run exposed seven existing failures/errors: one missing
archived Bookshelf lookup, five obsolete legacy collection tests, and one
named-output source-location expectation. All seven reproduce using a copied
library restored from the pre-cleanup MT snapshot. They remain outside this
naming cleanup; the complete historical suite is not claimed green. Five
source-spelling-dependent Range/Loop/parameter tests were updated to exercise
the new local spelling, preserving their geometry and source-edit assertions.

Recheck the audit without editing files:

```powershell
.\.venv\Scripts\python.exe -B mt_reference_style.py
.\.venv\Scripts\python.exe -B -m unittest tests.test_local_algorithm_references
```

Current result: 187 scanned files, zero remaining redundant local qualifiers.
Raw local evidence: `output/local-reference-before.json`,
`output/local-reference-after.json`, `output/local-reference-migration.json`,
`output/local-reference-structure.json` and
`output/local-reference-baseline-tests.log`.

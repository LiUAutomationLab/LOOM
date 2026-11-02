# B1–B5 source migration audit

All **11 active MT files** now use the same executable structure: an explicit
`methodSignature`, configurable inputs in `configuration`, and one `algorithm`
containing direct `module Class instance;` declarations and their bindings.
There are no remaining `geometry`, `collections`, `components`, `expressions`
or `primitive` section wrappers in these five project trees.

| Project | MT files, including library and examples | Result |
|---|---:|---|
| B1 / GrasshopperBenchmarks | 5 | Migrated all five |
| B2SimpleTruss | 2 | Migrated root; reusable Truss already current |
| B3SlopedRoof | 2 | Root and TrussArray already current |
| B4DiagonalPanels | 1 | Already current |
| B5WovenCurves | 1 | Already current |

## Changed MT source

- `model_library/User Library/GrasshopperBenchmarks/B1VariableThicknessPipe.mt`
- `model_library/User Library/GrasshopperBenchmarks/library/VariablePipe.mt`
- `model_library/User Library/GrasshopperBenchmarks/library/StationToProfileWide.mt`
- `model_library/User Library/GrasshopperBenchmarks/StationProfileMapExample.mt`
- `model_library/User Library/GrasshopperBenchmarks/IntegerPointMapExample.mt`
- `model_library/User Library/B2SimpleTruss/B2SimpleTruss.mt`

B1 and B2 roots previously had no formal method signature. They now explicitly
publish their configured inputs and intended outputs. B1 exports skin, stations,
sections and count. B2 exports beams, joints, jointCenters and baseline, retaining
the baseline previously visible in its preview. Internal instance outputs are
not automatically exported. All pre-existing helper public port names/types,
configuration defaults/domains, and saved node positions are retained.
`StationToProfileWide.radiusScale` remains internal configuration so that the
adapter still has the one-item/one-result `Method<Station,Profile>` contract.

VariablePipe uses `Collections.CountItems<Station>` in place of the old
`Collections.Count` compatibility specialization. Its station law, ordering,
profile construction and loft call remain authored in MT.

## Runtime correction found by migration

The native loft had been executable through the legacy recipe evaluator only.
The typed MT call runtime now invokes the same `geometry_backend.loft_circles`
operation, with the `ruled` and `solid` options parsed from the LoftSurface MT.
No pipe/station/radius modelling algorithm was added to Python. Nested lofts
preserve profile order, and preview projection resolves that provenance to
public profile IDs when the caller exports the profiles. Literal profile lists
without provenance also execute; a missing backend fails explicitly.

VariablePipe and the adapter now both have an MT body graph, so Studio offers
Modelling view and Implementation view consistently. An unbound adapter still
requires its declared `Station item`; opening its definition alone cannot
produce circles until that input is supplied.

The full helper-folder audit also found that KG scope resolution did not follow
B3 TrussArray's explicit call to B2's Truss. The index and scoped catalogue now
include explicitly referenced definitions and their transitive dependencies.
Dependency hashes participate in revision invalidation. This does not enroll the
other project's unrelated files or change graph-query entry paths. The read-only
KG visualization follows the same dependency metadata.

## Verification

**163 distinct Python checks passed across the combined run and targeted KG
rerun; 80 UI helper checks passed.** See
`output/active-migration-verification.json`, `output/active-migration-final-tests.log`,
`output/active-migration-kg-regression.log` and `output/active-migration-ui-tests.log`.
The combined run first exposed the KG helper dependency issue above; the
targeted rerun verifies its correction and the additional dependency-isolation
regression. This is the relevant regression set, not a claim that every
historical repository test has been run or modernized.

- `tests/test_active_benchmark_migration.py` audits every active source, its
  public interface and graph, and checks migration idempotence and KG algorithm
  indexing. It compares all five default native previews against the saved
  pre-migration source, including exact point coordinates, curve samples,
  triangle meshes, topology and native measurements.
- Current B1/B2 tests change parameters, check analytic area/volume and ordered
  results, edit actual module bindings, and save/reopen MT source and node layout.
- Existing modelling-law tests change only MT dependencies and observe different
  native geometry. Map configuration tests save a different selected adapter
  and verify the resulting B1 kernel geometry.
- Historical recipe-editing tests are explicitly named legacy compatibility
  tests and use `tests/fixtures/active_benchmarks_pre_complete_migration.zip` in
  isolated temporary libraries. Studio never loads this fixture. Current-model
  acceptance tests use the actual migrated installed sources.
- `output/active-benchmarks-migration-audit.json` records the file-by-file audit.
  The six files above are the only changed model sources in this migration;
  all 150 Standard Library and 23 archived MT files remain byte-identical to the
  checkpoint taken before this work.

## What to check in Studio

Browser checks confirmed the VariablePipe view controls, the unbound adapter's
view controls, and B1's native preview changing from 7 to 11 profiles / 6 to 10
faces after a parameter edit. Undo restored the original draft. Screenshots:

![Migrated VariablePipe modelling view](C:/Users/mehta77/Downloads/cadagent_mt_only/output/variable-pipe-migrated-views.png)
![Migrated B1 native preview](C:/Users/mehta77/Downloads/cadagent_mt_only/output/b1-migrated-native-preview.png)

1. Reload B1 and open `library/VariablePipe` in Node modeller. Switch between
   Modelling view and Implementation view; inspect its five actual MT calls and
   their connections, including the typed count and loft.
2. In B1 Configure, change stationCount and radius. Check the circles and native
   open shell in 3D; save and reload to verify the parameters persist in MT.
3. Open StationProfileMapExample, choose StationToProfileWide in Configure, and
   inspect the three larger circles. The selected adapter's own Node view has
   the same two presentation controls.
4. In B2 change runCount and height, inspect the three beam paths and joint
   spheres, then move a node, save and reload. B3 still reuses the same Truss.
5. Open B3–B5 and inspect both presentation modes and their algorithm source.

## Scope and next step

This completes the active-project source-structure migration, not Grasshopper
feature parity. B1 remains a native circular-profile open ruled shell; arbitrary
surfaces, smooth general lofts and Grasshopper data-tree semantics are not added.
Grasshopper numerical reference measurements for B1–B5 remain pending.

The immediate next step is user acceptance of the modelling/source/save workflow
above, followed by capturing Rhino/Grasshopper reference outputs for the five
benchmarks and comparing their geometry numerically. Paused ThreeSectionWingLoft
and archived projects remain outside this migration.

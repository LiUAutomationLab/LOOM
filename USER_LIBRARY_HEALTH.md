# Active User Library health check

Checked on 2026-11-19 in the local `paper1` checkout. The scope is every `.mt`
under `model_library/User Library`, excluding its `old` subtree. All 92 files
were loaded through `library_workspace`, validated and passed through the same
`evaluate_workspace` path used by Studio. No MT source file was rewritten.

## Confirmed defect and correction

The unscoped catalogue assigned the same method ID to
`WingConfigurator.library.WingRib` and `WingTutorial.WingRib`. Recipe validation
and the evaluator address methods by ID, so one class could receive the other
class's input contract or be rejected as ambiguous. The catalogue also contained
two pairs of name collisions in archived composite definitions.

The initial repair disambiguated colliding IDs with the qualified class name.
The subsequent [identity hardening](IDENTITY_HARDENING.md) gives every method a
stable ID derived from project ID, class ID and operation, in both full and
scoped catalogues. Unambiguous legacy recipe IDs remain readable through lookup
aliases. The compiler cache version is advanced.
No modelling rules were added to Python; both WingRib MTs keep their names,
signatures and geometry algorithms. No archived MT source was changed.

This restores these eight active models:

| Project | Model |
| --- | --- |
| AircraftConfigurator | AircraftConfigurator.mt |
| BWBConfigurator | BWBConfigurator.mt |
| PylonConfigurator | AftPylonPair.mt; UnderWingPylon.mt |
| TailConfigurator | HorizontalTail.mt; VerticalTail.mt |
| WingConfigurator | WingConfigurator.mt; library/WingRib.mt |

## Full inventory results

- 73 classes execute with their declared defaults and produce nonempty outputs.
  Of these, 69 produce preview geometry and four are numeric shape/section laws.
- One additional class, `WingTutorial/ComposedWing.mt`, intentionally returns an
  empty rib list. Its source identifies it as a starter for the assistant
  composition exercise. It is not counted as a completed wing.
- 15 reusable helpers declare required caller inputs. Opening them alone yields
  the expected required-binding diagnostic rather than invented geometry.
- Three MT interfaces declare contracts only and intentionally have no geometry.
- No catalogue errors, unexpected runtime errors, invalid preview meshes or
  nonfinite mesh vertices remain in this default-configuration scan.

| Project | Default executable | Empty starter | Requires caller inputs | Interfaces |
| --- | ---: | ---: | ---: | ---: |
| AftFuselageConfigurator | 2 | 0 | 0 | 0 |
| AircraftConfigurator | 1 | 0 | 0 | 0 |
| B2SimpleTruss | 2 | 0 | 0 | 0 |
| B3SlopedRoof | 2 | 0 | 0 | 0 |
| B4DiagonalPanels | 1 | 0 | 0 | 0 |
| B5WovenCurves | 1 | 0 | 0 | 0 |
| BWBConfigurator | 2 | 0 | 0 | 0 |
| FuselageConfigurator | 4 | 0 | 0 | 0 |
| FuselageTutorial | 8 | 0 | 0 | 0 |
| GrasshopperBenchmarks | 4 | 0 | 1 | 0 |
| NacelleConfigurator | 3 | 0 | 0 | 0 |
| NoseConfigurator | 3 | 0 | 0 | 0 |
| PylonConfigurator | 3 | 0 | 0 | 0 |
| SaddleRoof | 2 | 0 | 0 | 0 |
| SimpleFuselage | 8 | 0 | 5 | 0 |
| SplineWing | 6 | 0 | 2 | 0 |
| TailConfigurator | 2 | 0 | 0 | 0 |
| WingConfigurator | 2 | 0 | 5 | 0 |
| WingTour | 1 | 0 | 0 | 0 |
| WingTutorial | 16 | 1 | 2 | 3 |

## Reusable helpers that require caller inputs

- `GrasshopperBenchmarks/library/StationToProfileWide.mt`
- `SimpleFuselage/library/RingFrame.mt`
- `SimpleFuselage/library/RingFrameBuilt.mt`
- `SimpleFuselage/library/RingFrameFromItem.mt`
- `SimpleFuselage/library/SectionAt.mt`
- `SimpleFuselage/library/Stringer.mt`
- `SplineWing/library/Rib.mt`
- `SplineWing/library/RibFromStationThickness.mt`
- `WingConfigurator/library/CamberSupportsAtSection.mt`
- `WingConfigurator/library/ControlRibAtSection.mt`
- `WingConfigurator/library/RibPlateAtSection.mt`
- `WingConfigurator/library/WingSectionAtStation.mt`
- `WingConfigurator/library/WingSpanMembers.mt`
- `WingTutorial/library/LightenedWingSegmentRib.mt`
- `WingTutorial/library/WingSegmentRib.mt`

## Verification

- `python -m unittest tests.test_active_user_models`: all active files, distinct
  same-named classes, scoped catalogues, source overrides and eight configuration
  variants. Source hashes are checked before and after, including the archive.
- Variants cover reduced detail, a mirrored wing with control deflection,
  elevator/rudder deflection, both pylons, the BWB, and switching the aircraft to
  its BWB branch. Assertions verify rib counts, negative-Y mirror placement and
  real BWB cabin/body outputs.
- `node ui/test-active-user-models.mjs`: both WingRib classes, the complete wing
  and the complete aircraft render nonblank 3D canvases and node graphs. No MT
  save/create/delete request is made. Screenshots: `output/library-health/`.
- The existing class-feature, fuselage, spline-wing, replacement-chain, tutorial
  and standard-library checks were also run. Their baseline exceptions are
  recorded below rather than reported as passing.

## Limits and existing regression exceptions

This checks the saved defaults and eight selected configurations, not every
combination in every parameter domain. Geometric `check` constraints still
reject invalid combinations. The aircraft intentionally exports a mixture of
surfaces, solids and curves; its entire fuselage is not claimed to be one closed
solid. This work does not establish Grasshopper/Rhino numerical equivalence.

The broader 46-test run reported 43 passes, two failures and one error:

- `test_bookshelf_spacing_respects_the_reused_leg_height_domain`: an archived
  Bookshelf lookup still uses its pre-archive qualified name.
- `test_class_identity_metadata_frames_and_references`: the regex-based check
  does not include parameters inherited by `Geometry.Solids.TubesAlongLines`.
- `test_actual_model_routing_is_recorded_and_persisted`: the tutorial fixture
  expects one supervisor invocation; the current agent makes seven.

All three failures reproduced unchanged with the original compiler loaded in
an isolated Python process. They predate this fix. Archived models and the
agent loop are outside this model-repair change.

## Subsequent aircraft project

AircraftConfiguratorV2 adds 20 MTs after the audit above. The combined acceptance
run on 2026-11-19 passes the active-library checks for all 112 user MTs outside
`old`. See AIRCRAFT_CONFIGURATOR_V2.md for the new project's geometry,
replacement, browser and persistence evidence. The original audit remains above
as a record of the 92-file library before that addition.

The subsequent reference/structure refinement is recorded in
AIRCRAFT_REFERENCE_REFINEMENT.md. The expanded 120-MT active library passed the
same checks, including the circular-arc fuselage examples. Removing the unused
initial BlendedStations prototype leaves 119 active MTs. Existing projects outside
AircraftConfiguratorV2 were not rewritten by that refinement.

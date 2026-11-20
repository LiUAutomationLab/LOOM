# Layered aircraft configurator V2

> Historical record of the first implementation. The current shapes, structure,
> reference presets, counts and evidence are described in
> **AIRCRAFT_REFERENCE_REFINEMENT.md**. The initial ruled-body construction and
> plate-like frames described below have been superseded.

Implemented locally on `paper1`. This is a new independent project; the existing
AircraftConfigurator and its component projects have not been replaced.

## Open and test

Refresh LOOM at <http://127.0.0.1:3031/>. Open **Aircraft Configurator V2 → Aircraft**
(`model_library/User Library/AircraftConfiguratorV2/Aircraft.mt`).

1. Open **3D**. The default aircraft has 31 closed native solids, including two
   wings, ten ribs, four solid spars, seven fuselage frames, three tail pieces,
   two engine fairings and two pylons. Hide `wings` and `fuselage` under Visible
   outputs to inspect the structure. Visibility changes are MT draft edits.
2. Open **Configure → Replaceable components**. Change `fuselage` among
   RegularFuselage, DoubleBubbleFuselage and BlendedWingBody. Change `wing` to
   SlimWing and `rib` to LightenedRib. These are explicit interface implementations,
   not classes selected just because their port names happen to match.
3. Change span, sweep, root/tip chord and rib count. Span means total tip-to-tip
   span, including the chosen fuselage footprint. Rib count is per half-wing.
   Zero removes all wing ribs. The blended centre-body deliberately has no
   conventional tail, leaving 28 solids at the default rib count.
4. Inspect **MT source**. Class selection writes `redeclare` statements; parameter
   edits change configuration defaults. Nothing is saved until Save MT. Save,
   reopen and confirm the parameters and replacement choices persist.
5. Open the reusable Wing class to change its independent upper/lower tangent
   strengths, or replace its root/tip airfoil implementations. The main aircraft
   intentionally exposes fewer controls.

The current app already supplies replacement controls, generated-instance
inspection, source editing and node views. No alternate canvas model or
aircraft-specific Python geometry generator was introduced.

## Size and layers

| Measure | Existing AircraftConfigurator | New Aircraft |
|---|---:|---:|
| Top-level source lines | 418 | 69 |
| Main configuration parameters | 62 | 8 |
| New project MT classes | — | 20 |

The reduction is in the model a user assembles and configures. It is **not a claim
that total library source became smaller**: reusable contracts, profiles, station
bodies, slicing and placement helpers were added. Most project classes are
15–36 lines; TangentWing is 63 lines and the main assembly is the longest at 69.
Several adjacent bindings share a line; these counts are descriptive, not a
performance or usability benchmark.

```mermaid
flowchart TD
  A[Aircraft: 8 controls] --> F[Replaceable FuselageConstructor]
  F --> S[Station laws: positions / widths / heights]
  S --> B[Replaceable station body]
  B --> P[Replaceable tangent section loop]
  P --> L[Ruled spline skins + planar caps + native closed solid]
  F --> D[Wing roots / tail datum / tail policy]
  D --> W[Two replaceable WingConstructor instances]
  W --> AP[Replaceable root and tip tangent airfoils]
  AP --> L
  W --> R[Actual wing solid + ordered rib frames / chords]
  R --> RI[Replaceable RibConstructor instances]
  RI --> SL[Two-plane slice of supplied solid]
  SL --> H[Optional native circular through-hole]
  W --> E[Engine mounts and spars follow selected wing]
  F --> FR[Fuselage frames slice selected body]
  D --> T[Tail assembly]
```

The main loop contains explicit replaceable wing and rib module declarations.
Each generated wing and rib has a unique runtime instance path and a named solid.
The three top-level replacement choices apply to the corresponding declaration:
one wing choice for both wings and one rib choice for all generated ribs. This
does not introduce a different class choice for every individual generated rib.
Scripted loops remain visible as source/implementation logic; no artificial MT
class was invented for every local variable.

## Contracts and project classes

Reusable interfaces are in `Standard Library/Geometry/Interfaces`:

| Interface MT | Minimum contract | Current project implementations |
|---|---|---|
| FuselageConstructor | Length, width, height → solid, two wing roots, tail root, tail enabled | RegularFuselage, DoubleBubbleFuselage, BlendedWingBody |
| WingConstructor | Name, root frame, semi-span, sweep, chords, side, rib count → solid, tip frame, engine mount, rib frames/chords | TangentWing, SlimWing |
| RibConstructor | Name, actual wing solid, section frame, chord, thickness → solid | SolidRib, LightenedRib |
| BodySectionConstructor | X, width, height → ordered spline edges | TangentOvalSection, TangentDoubleBubbleSection |
| StationBodyConstructor | Ordered position/width/height lists → solid | SplineStationBody, DoubleBubbleStationBody |

The project-specific FuselageStationsConstructor lives in
`AircraftConfiguratorV2/library/Interfaces`: it includes this project's wing/tail
attachment and conventional-tail policy. Standard Library interfaces do not
depend on AircraftConfiguratorV2.

Project folders are `library/Fuselages`, `Layout`, `Wings`, `Structure`, `Tail`
and `Propulsion`. Inheritance removes repeated assembly algorithms:

- RegularFuselage implements the public fuselage interface over SectionedFuselage.
  DoubleBubbleFuselage changes the section-body implementation; BlendedWingBody
  changes the station/attachment law.
- SlimWing inherits TangentWing and replaces both airfoil constructors with the
  standard SlimTangentAirfoilProfile. Both profiles use SplineCurve with explicit
  tangents; there is no NACA call in the aircraft's transitive execution trace.
- LightenedRib inherits the actual wing-slicing algorithm from SolidRib and
  subtracts a through-cylinder. It does not reconstruct an unrelated airfoil.
- Frame and engine assemblies reuse typed lists and PlanarFrame attachment
  records rather than forwarding independent X/Y/Z wires everywhere.

## Standard Library additions

Generic MT compositions are placed in the existing Geometry categories:

- Points: PointInPlanarFrame.
- Planes: FrameStations.
- Curves: TangentSplineLoop.
- Profiles: TangentOvalSection, TangentDoubleBubbleSection,
  TangentAirfoilThroughPoints, SlimTangentAirfoilProfile.
- Solids: CappedSplineLoft, SplineStationBody, DoubleBubbleStationBody,
  SliceAtPlanarFrame, CircularHoleAtFrame, PlateFromCorners.
- Interfaces: the five contracts listed above.

The only new Python geometry change preserves the already computed extrusion's
native BREP in `geometry_extrusion.py`. Previously that result contained a mesh
and measurements but omitted the topology required by subsequent placement.
The change is generic; aircraft proportions, contours, loops and bindings are
defined in MT. A regression extrudes a generic rectangular plate, places it at a
rotated frame, and verifies native volume and point containment.

## Acceptance evidence

`tests/test_aircraft_v2.py` checks:

- All 12 fuselage × wing × rib combinations return valid closed native solids
  with positive volumes and populated preview meshes.
- Both wing tips preserve the requested total span despite changing body width.
  Engine mount points classify inside the selected wing solid; each rib receives
  its own parent wing's actual geometry.
- Native point classification distinguishes the double-bubble waist from an
  ordinary oval body. SlimWing decreases wing volume.
- Each lightened rib removes the independently calculated cylinder volume,
  `pi * radius^2 * thickness`; centre points change from inside to outside.
- KG options expose precisely the declared implementations of each interface.
  Selection edits a draft; saving and reopening preserves it and its geometry.
- Zero ribs, sweep changes, invalid span rejection and two additional complete
  parameter sets exercise the source-driven parameter path.
- Editing the station-height law in MT alone scales actual fuselage volume by
  0.8, without changing Python or the saved production file.

`ui/test-aircraft-v2.mjs` exercises the local browser: full default 3D preview,
three replacement selectors, composed replacement source, the blended preview,
both node views and node dragging. It saves screenshots under
`ui/output/aircraft-v2` and makes no source-save calls.

Run with `.venv\Scripts\python.exe -B -m unittest tests.test_aircraft_v2 -v`,
then from `ui` run `node test-aircraft-v2.mjs` against port 3031.
The wider checks also cover active user models outside `old`, native sewing,
canonical Standard Library structure and the preceding method-identity changes.

Acceptance run on 2026-11-19:

| Check | Result |
|---|---|
| Aircraft-specific tests, including 12 replacement combinations and small/larger sets | PASS — 7 tests |
| All 112 active user MTs, required-input/interface roles, legacy configurator variants and namesake regression | PASS — 3 tests |
| Native closed-surface geometry, durable method identity and canonical Standard Library validation | PASS — 18 tests |
| Browser 3D, replacement drafts, both node views and dragging, no source saves | PASS |

These are selected checks, not a claim that the entire historical repository
test suite is green. An additional existing visibility persistence test compares
Python's newline-normalized `read_text()` with preserved CRLF source and fails
that equality on this checkout; its other eight native/visibility tests passed.
Older archived-example test limitations are recorded in USER_LIBRARY_HEALTH.md.

## Explicit limits and next step

- CappedSplineLoft makes **real native ruled spline faces and a sewn closed
  solid**. It is piecewise ruled between stations, not a smooth longitudinal
  multi-section loft. TangentOvalSection approximates an ellipse with splines.
- BlendedWingBody is a wide, shaped centre-body joined spatially to separate
  outer wings. There is no claim of a smoothly blended or boolean-unified
  aircraft solid. Every exported solid is individually checked.
- Engine pods are closed simplified fairings, without an intake, fan or duct.
  Frames and solid spars are geometric examples, not a structural design result.
- The reduced controls intentionally omit cockpit/windows, independent aft
  engine layouts, control surfaces, twist and dihedral, detailed nacelle internals
  and the old configurator's many detail switches. This is not full feature parity.
- Attachments use PlanarFrame with heading about Z; arbitrary 3D frame orientation
  is not added. Individual parameter domains do not guarantee every combination
  is compatible: too little span for a wide body is rejected.

The immediate next step is a visual review of these three body variants and the
two wing/rib alternatives. After acceptance, add the most useful missing aircraft
feature as another small reusable MT layer. Smooth multi-section body/wing
blending should be tracked as a separate geometry capability.

# Reference-inspired aircraft and reusable structure

The first V2 implementation used too few straight body transitions and broad
section plates with small circular holes. The current version replaces those
builders. The original configurator projects are preserved; all new examples
are in `model_library/User Library/AircraftConfiguratorV2`.

## Open these models

| Model | Fuselage length / span controls | Layout | Native solids |
|---|---|---|---:|
| Airliner777Inspired | 73.9 m / 64.8 m | Long barrel, swept wings, underwing nacelles, conventional tail | 117 |
| BusinessJet | 30.4 m / 30.35 m | Slender body, aft-mounted nacelles, T-tail | 82 |
| BlendedTransport | 24 m / 50 m | Lifting centre-body, swept outer wings, dorsal nacelles | 63 |

The airliner length/span values follow [Boeing's 777-300ER specifications](https://www.boeing.com/commercial/777).
Business-jet length/span values follow [Gulfstream's G650ER product sheet](https://assets.gulfstream.aero/downloads/22_464552_G650ER_Product_Sheet_PROD_DAM.pdf).
The BWB planform and dorsal mounting are inspired by [NASA's X-48 research imagery](https://www.nasa.gov/gallery/x-48-blended-wing-body/)
and its [configuration presentation](https://ntrs.nasa.gov/api/citations/20090020686/downloads/20090020686.pdf).
The 24 m / 50 m BWB scale is a chosen concept, not an X-48 measurement.

These are conceptual geometry models. Chords, body diameters, sweeps, attachment
positions and internal member sizes are chosen approximations, not recovered
manufacturer geometry or certified aircraft structure.

## What changed

- **Conventional bodies:** a constant-diameter cabin barrel and rounded nose/aft
  transitions replace the earlier small number of conical/ruled panels.
- **BWB:** spanwise tangent-airfoil sections now define the lifting centre-body.
  Its outboard sections share the ordinary wing's root chord/profile and
  attachment plane. It is not a flattened oval fuselage.
- **Fuselage frames:** thin slices of the actual selected body have a matching
  inset core removed, producing open perimeter rings. The default axial pitch is
  1 m. Regular/business presets have 53/22 frames; the BWB preset has six.
- **Longitudinal structure:** four rails carry heavier 120 × 80 × 8 mm L-section
  longerons. The remaining rails carry 40 × 25 × 3 mm L-section stringers:
  eight on regular/business bodies, four on double-bubble, and eighteen on BWB.
  Both reuse Standard Library `LongitudinalMembers` and `AngleStringer`; the
  longerons replace four small stringers rather than overlaying duplicate solids.
- **Wing spars:** two spar positions, approximately 19% and 67% chord for the
  current tangent profile, replace cylindrical rods. Each spar has a tapered web
  and two flanges, fused into one valid native solid. Its depth is sampled from
  the selected wing's actual root/tip curves; sizing follows the thinner tip.
- **Tail structure:** both horizontal halves and the vertical fin reuse the same
  panel-structure builder: four ribs and two I-spars per panel (12 ribs and six
  spars total). Generic rigid frame placement orients the fin and all its members
  together. Spar extremities are intersected with their actual panel skins. The
  tailless BWB explicitly returns no tail or tail structure.
- **Replaceable profile:** an explicit `AirfoilProfileConstructor` contract takes
  chord, leading-edge X and station and returns upper/lower native splines.
  Tangent, symmetric tangent and NACA implementations declare this interface.
  A unit profile is selected once in Aircraft and passed into wings, spar
  sampling and the exact outer sections of the BWB centre-body. The older
  tangent-specific `AirfoilSectionConstructor` contract is preserved for legacy
  callers. Native interpolation and section lofting support B-spline boundaries;
  they do not introduce aircraft laws in Python.
- **Nacelles:** the shared smooth fairing now has an explicit cylindrical passage,
  leaving an annular cowling rather than a closed bullet. The same builder is
  placed under wings, beside the aft fuselage, or over the BWB.

## Reuse and ownership

All three presets instantiate the same `Aircraft.mt` assembly. BusinessAircraft
and BlendedAircraft only redeclare the fuselage class; its explicit outputs
provide the corresponding tail/engine policy and attachment frames.

The fuselage, wing, rib and airfoil interfaces remain explicit MT contracts. Fuselage
and wing contracts now also expose the geometry skeleton needed by structure.
All implementing classes and callers were updated; unsupported replacements
are not inferred from a class's name.

```text
Reference preset: eight configuration values
  → shared Aircraft assembly
    → replaceable fuselage
      → MT section/planform law
      → shared smooth loft → native body + rails
      → scaled native core
    → shared perimeter frames + L-section stringers and heavier longerons
    → replaceable wings and ribs
      → actual section curves → shared tapered I-spars
    → shared tail panels, ribs and spars; shared nacelles, using family datums
```

Reusable components are in the existing Standard Library categories:

| Category | MTs |
|---|---|
| Points | BezierPoint, CurvePoint |
| Curves | BezierCurve, TrimBezierCurve, InterpolatingSpline, TransformSpline, TrimSpline |
| Profiles | TangentAirfoilSection, SymmetricAirfoilSection, NacaSampledSides, NacaAirfoilSection, PlacedAirfoilSection, BlendedAirfoilSection |
| Surfaces | BezierSurface, CubicLoftPatch |
| Solids | SmoothSplineLoft, NativeSectionLoft, SplineStationBody, ScaleSolid, SweepSection, AngleStringer, TaperedIBeam, PlaceSolidInFrame |
| Assembly | LongitudinalMembers |
| Boolean | BooleanUnion, BooleanIntersection and existing BooleanDifference |

`CubicLoftPatch.mt` computes the control nets, including shape-preserving
longitudinal derivatives. `SmoothSplineLoft.mt` assembles the faces/caps and
derives rails. `AngleStringer.mt` explicitly defines the six vertices of its
L section. `TaperedIBeam.mt` composes three plate MTs and two Boolean unions.
Aircraft proportions, section order, loops, clearances and mounting rules stay
in MT.

The shared top-level assembly retains eight controls (the older
AircraftConfigurator has 418 lines and 62 controls). This measures the public
assembly, not total library source: reusable geometry and structure are factored
into additional MT classes. SlimWing preserves the common root section and
changes the tip section, keeping the body attachment consistent.

The Python additions `geometry_control_net.py` and `geometry_curve_tools.py`
translate supplied control points, paths/profiles, scale factors, frames and
solid operands into Open CASCADE calls. They have
no aircraft-name dispatch, preset dimensions, station generation or structural
layout rules. Display triangles are derived from the checked native geometry.

## Verification and review

`tests/test_aircraft_structure.py` independently checks:

- L-stringer volume against its explicit L-section area times a straight length.
- I-beam volume, web/flange material and the open space beside its web.
- Matching patch seam coordinates and first derivatives divided by the physical
  station interval, including unequal interval lengths.
- All three reference presets: valid closed native solids, expected spans,
  structural counts and family-specific engine mounting.
- Empty frame centres, material near the perimeter, and a representative barrel
  frame occupying less than 15% of the corresponding full section slice.

`tests/test_aircraft_v2.py` covers all 16 fuselage/wing/rib combinations,
replacement discovery, source save/reopen, real rib-hole subtraction, MT-authored
shape changes, additional size sets, and invalid span rejection.

`tests/test_aircraft_extensions.py` checks heavier longeron area/volume, generic
B-spline transform/trim, all three presets with a NACA replacement, identical BWB
shoulder/wing-root sections, and representative ribs/spars contained within each
horizontal and vertical tail panel. A dense independent 401-point NACA 0012
comparison measured maximum distance about 0.000206 × chord at 24 samples per
side; acceptance bounds it by 0.00025 × chord (0.25 mm per metre).

The browser checks cover real 3D rendering, replacement draft edits, both node
views and dragging. Screenshot scripts also change output visibility through the
actual UI; they do not save those visibility drafts. Screenshots are under
`ui/output/aircraft-refined`.

`ui/test-aircraft-structure.mjs` checks temporary inspection of 8 stringers,
4 longerons, 12 tail ribs and 6 tail spars, then restores all 117 airliner
results. Colour/isolation controls make no POST requests and save no source.
Current screenshots are under `ui/output/aircraft-structure`.

Selected acceptance results (2026-11-19): all 121 active User Library MTs pass
their default execution or explicit caller-input/interface checks. The three
presets pass with tangent and NACA profiles; patch seams, longitudinal section
volumes, I-beam material/voids, tail containment and legacy arcs pass. Canonical
Standard Library checks and browser structural isolation pass. All sixteen
fuselage/wing/rib combinations and NACA replacement save/reopen pass with the new
structure. The browser also passes a combined NACA, slim-wing, lightened-rib and
BWB draft, including both node views and dragging. This is not a claim that
every historical repository test passes.

The seven-test V2 suite finishes successfully, including smaller/larger size
sets, zero ribs, parameter edits, invalid-span rejection and NACA replacement
save/reopen. The six closed-surface native regression tests also pass. Display
unit checks pass (seven output-filter tests and four GPU reconciliation tests).

For visual review, open each preset in LOOM at <http://127.0.0.1:3031/>:

1. Inspect 3D with the skins visible and Color solids by output enabled.
2. Under Visible outputs use Only next to longerons, stringers, tailRibs or
   tailSpars. The camera fits that actual geometry; Show all outputs restores
   the full view. No modelling dimensions are inflated. Temporary isolation
   does not alter MT. Checkboxes remain persistent visibility edits to the draft.
3. Change length/span/chords and rib count in Configure. Save MT only when you
   want to retain a draft.
4. Open the shared Aircraft class to select alternative fuselage/wing/rib/airfoil
   classes. Choose Geometry.Profiles.NacaAirfoilSection for a NACA 0012 spline
   fit, or TangentAirfoilSection to restore the tangent profile. Save the shared
   class to propagate that choice to the three reference wrappers; changing a
   wrapper's parameters does not change the shared class's profile selection.
5. TailAssembly has its own explicitly replaceable symmetric profile, so main
   wing profile selection does not impose camber on the tail.

## Limits

- Native body patches are smooth across shared stations along the loft direction. The separate
  body/wing solids are not a globally faired, boolean-unified aircraft skin;
  global G2 wing-body blending and raked wingtips are not implemented here.
- NACA curves interpolate samples; they are not exact analytic airfoils. This
  adapter deliberately reuses NacaFourDigitProfile's MT law. Its symmetric
  default is the closed-trailing-edge 0012 law; nonzero camber retains the older
  law's thickness perpendicular to the chord, rather than perpendicular to the
  camber line. It is not an exact cambered NACA four-digit implementation.
- Spar positions are normalized curve-parameter fractions, not guaranteed chord
  percentages across different profile families. NACA replacement propagates
  actual shape and depth, but does not yet implement a chord-coordinate spar rule.
- Cold native evaluations still include costly Boolean cuts and intermediate
  face meshing. Temporary display inspection avoids that computation; it does
  not make source or parameter changes free. Deferring internal face previews
  until they are public outputs is a useful next performance task.
- A scaled core is an economical template for frame depth, not an exact constant
  normal offset. BWB ring frames are confined to the forward region before the
  short shoulder trailing edge: farther aft the geometry needs a different,
  multi-bay structural layout. Very short incompatible shoulders are rejected.
- Frames, rib plates and I-spars are idealized geometric structures. There are no
  fasteners, load/stress validation, buckling checks or manufacturer structural
  dimensions. Wing rib spacing/count remains a configuration choice.
- The cowling passage is simple; fans, detailed ducts, landing gear, windows,
  control surfaces and manufacturing details are not modelled.

The next useful step is to accept the three silhouettes and the shared structural
layout visually, then add one reusable missing detail at a time. Detailed BWB
multi-bay structure and a fully faired outer wing-body transition are separate
geometry tasks.

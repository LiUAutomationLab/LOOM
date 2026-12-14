# Reference-inspired aircraft and reusable structure

The first V2 implementation used too few straight body transitions and broad
section plates with small circular holes. The current version replaces those
builders. The original configurator projects are preserved; all new examples
are in `model_library/User Library/AircraftConfiguratorV2`.

## Open these models

| Model | Fuselage length / span controls | Layout | Native solids |
|---|---|---|---:|
| Airliner777Inspired | 73.9 m / 64.8 m | Long barrel, swept wings, underwing nacelles, conventional tail | 138 |
| BusinessJet | 30.4 m / 30.35 m | Slender body, aft-mounted nacelles, T-tail | 90 |
| BlendedTransport | 24 m / 50 m | Lifting centre-body, swept outer wings, dorsal nacelles | 92 |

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
  1 m. Airliner/business presets now have 74/30 frames over the full length.
  The nominal tangent-profile BWB has 24 stations producing 35 actual pieces;
  branched aft bays retain their disconnected pieces instead of ending the layout.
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
4 longerons, 12 tail ribs and 6 tail spars, then restores all 138 airliner
results. Colour/isolation controls make no POST requests and save no source.
Current screenshots are under `ui/output/aircraft-structure`.

## Nose/tail coverage correction (2026-11-26)

The earlier model deliberately limited conventional frames to 16-88% of body
length, skipped two rail segments at each end of station bodies, and trimmed
BWB section rails to 15-85% of curve parameter. These were modelling cutoffs in
MT, not a preview visibility problem.

The aircraft now requests full longitudinal paths and the full frame interval.
The generic longitudinal builder retains its old trim option for other callers;
Aircraft explicitly sets `trimEnds = false` and supplies the actual body as an
envelope. Native intersection clips projecting member material to that body.
Conventional swept member end faces stop only millimetres from the finite nose
and tail caps. Frames retain their normal half-pitch inset at each end; they do
not place a ring at a zero-area tip.

BWB rails retain a small explicit 0.5% curve-parameter clearance at sharp,
zero-thickness section edges. Its new `memberReferences` output specifies
spanwise across directions that turn the flanges inward at outboard boundaries.
Every conventional fuselage implementation explicitly returns an empty reference
list for the original radial orientation. The shared Aircraft assembly passes
these references alongside each selected stringer/longeron rail.

`FuselageFrames.mt` constructs thin slab boxes using native `SolidBounds` and
uses `BooleanIntersectionParts` followed by `BooleanDifferenceParts`. These
generic primitives return all valid native solid pieces in spatial order and
an empty list for empty volume. Existing single-solid Boolean contracts still
reject disconnected cuts. Frame station/piece loops and placement remain in MT;
the Python adapter only performs the requested native Boolean/measurement.
The process-local MT call cache permits bounded reuse of these native producer
results, while still skipping large list-gathering wrappers.

`tests/test_aircraft_end_structure.py` checks full station coverage for all four
families, every member's native extent against its supplied rail, size changes,
body containment, disconnected/empty Boolean results and cache invalidation.
The existing aircraft structure, replacement and NACA checks are updated for
the added frame stations. BWB piece counts may change with the selected profile;
station coverage and native validity remain the invariants.

`ui/test-aircraft-ends.mjs` captures all three saved reference presets and isolates
their frames, longerons and stringers using the actual 3D controls. Captures go
to `output/aircraft-ends`; inspection does not edit or save MT source. The native
bounds/containment tests are independent of screenshots and rendered mesh counts.

Observed saved-preset results on port 3031 (metres, 2026-11-26):

| Preset | Frame stations / solid pieces | Stringer X extent | Longeron X extent | Total native solids |
| --- | --- | --- | --- | --- |
| Airliner777Inspired, length 73.9 | 74 / 74 | 0.0019–73.8993 | 0.0050–73.8981 | 138 |
| BusinessJet, length 30.4 | 30 / 30 | 0.0020–30.3992 | 0.0054–30.3979 | 90 |
| BlendedTransport, length 24 | 24 / 35 | 0.0046–23.8927 | 1.6916–20.7109 | 92 |

The BWB's heavier longerons are deliberately on the shorter ±0.3-span section
rails; they do not span the global centre-body nose/tail. Each member reaches
the ends of its own supplied rail, subject to the edge clearance and native body
clipping. Changing that rail selection is a separate MT structural design choice.

The 2026-11-26 replacement rerun passes all sixteen fuselage/wing/rib combinations
with process-local native reuse enabled, as in Studio. It checks native solids,
all 24 requested default frame stations, actual-wing rib bindings and placement.
The saved-preset native checks and browser checks also pass for all three presets.

The NACA BWB aft station at X = 17.5 m exposed a mesher failure on a valid
trimmed frame face at the normal display deflection. Preview meshing now retries
at most twice at successively finer deflections; it retains every face and the
original native B-rep, and still rejects incomplete meshes or excessive vertex
counts. The focused MT-generated frame regression exercises the retry and checks
native common-volume equality with both its exact station slab and the body.

The focused full NACA replacement rerun now passes all three saved presets,
including the BWB's matching shoulder/wing sections. Other completed checks cover
KG replacement choices, MT draft/save/reopen, edited station laws, small/large
assemblies, zero ribs, invalid-span rejection, tail containment and canonical
Standard Library structure. The first broad run's old bounding-box precision and
fixed BWB piece-count assertions were corrected and independently rerun; the
NACA frame preview failure was reproduced, fixed and independently rerun too.
The expanded NACA frame test passes all 24 station labels and native slab/body
containment for every resulting piece. The final browser run after restarting
port 3031 passes all three presets and all frame/stringer/longeron inspection
controls without saving source edits or emitting browser errors.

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
  normal offset. Aft BWB stations retain separate native frame pieces where the
  body has disconnected bays. Connecting those pieces into a load-bearing
  multi-bay structure remains a separate design task.
- Frames, rib plates and I-spars are idealized geometric structures. There are no
  fasteners, load/stress validation, buckling checks or manufacturer structural
  dimensions. Wing rib spacing/count remains a configuration choice.
- The cowling passage is simple; fans, detailed ducts, landing gear, windows,
  control surfaces and manufacturing details are not modelled.

The next useful step is to accept the three silhouettes and the shared structural
layout visually, then add one reusable missing detail at a time. Detailed BWB
multi-bay structure and a fully faired outer wing-body transition are separate
geometry tasks.

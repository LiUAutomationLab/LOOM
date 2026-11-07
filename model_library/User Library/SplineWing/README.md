# SplineWing

Open **User Library → SplineWing → SplineWing** in LOOM, then use **Configure** or **3D**.

This is the left half-wing only. Its explicitly supplied upper/lower skins and
root/tip caps form one native solid through `Geometry.Solids.ClosedSurfaceSolid`.
The right wing remains removed. Saved parameter values and diagram positions
are retained.

| Public control | Default | Meaning |
|---|---|---|
| `span` | 10 m | Nominal full wingspan; the left tip is at Y = −span/2. |
| `sweep` | 30° | Leading-edge sweep in plan view; positive moves the tip aft (+X). |
| `rootChord` | 3 m | Root leading-edge to trailing-edge distance. |
| `tipChord` | 2 m | Tip leading-edge to trailing-edge distance. |
| `upperStrength` | 0.5 | Upper leading-edge tangent magnitude divided by section chord. |
| `lowerStrength` | 0.35 | Lower leading-edge tangent magnitude divided by section chord. |

Increase `upperStrength` to raise the upper bulge; increase `lowerStrength` to
deepen the lower bulge. They change geometric shape, not material strength.
The strengths are independently constrained to 0.05–1.5. The supported span
range is 0.1–100 m and sweep is −45° to +60°. Both chords accept 0.01–100 m.
Chord changes scale the local profile, including its thickness, while the
dimensionless tangency strengths stay unchanged. Sweep controls the leading
edge, so chord changes move the trailing edge and preserve leading-edge positions.

## MT layers

- `SplineWing.mt`: the saved left HalfWing instance, its section-list adapter,
  the explicit four-face list, and a ClosedSurfaceSolid instance.
- `library/HalfWing.mt`: root/tip placement, chord bindings, taper,
  sweep equation, two ruled skins and two PlanarSplineFace caps.
- `Geometry.Profiles.TangentAirfoilProfile`: leading/trailing points and two
  ordinary `Geometry.Curves.SplineCurve` instances. Tangent vectors and
  independent strengths are explicitly bound in MT.
- `Geometry.Surfaces.RuledSplineSurface`: native open face between matching
  root/tip spline curves.
- `Geometry.Surfaces.PlanarSplineFace`: planar cap from the ordered upper and
  lower profile splines, with curve reversal flags supplied in MT.
- `Geometry.Solids.ClosedSurfaceSolid`: sew the supplied native faces into one
  connected closed shell; validate and orient a positive-volume solid.

X is chordwise/aft, Y is spanwise, Z is up. The left tip leading edge is at
`[span/2 * sin(sweep)/cos(sweep), -span/2, 0 m]`.
Upper and lower section curves share leading/trailing endpoints. Both run
leading edge to trailing edge. Their leading tangents point +Z and −Z,
respectively; trailing tangents point +X. The trailing strength is fixed at
0.35 in the profile MT. A two-endpoint Hermite spline is represented exactly
by a native cubic Bezier curve; it is not a polyline approximation to the skin.

Python implements generic native splines, ruled faces, planar spline caps,
and face sewing/solid validation. It does not select profile points, tangency
directions, chords, sweep, wing layout or which faces close the wing. Those
choices are explicit MT calls and bindings. The 3D mesh is derived from native
Open CASCADE topology, which is carried between surface and solid operations.

The public `solid` output is the verified closed volume. `skin` retains the four
boundary faces for inspection, and `sections` exposes four profile curves.
The saved MT hides **skin** while viewing **solid** to avoid drawing coincident
faces twice (`outputs.skin.visibility = false;`). Visibility checkboxes edit
the MT draft; save to retain them on reopening.

## Solid rib from two planes

Open **SplineWing → WingWithRib**. Its two modelling nodes instantiate the saved
wing and `SplineWing.library.Rib`. Configure `station` (Y coordinate, default
−2.5 m) and `thickness` (default 0.04 m). The wing is a hidden public output;
**Show wing** displays it alongside the rib without changing the cut.

`library/Rib.mt` places two points at `station − thickness/2` and
`station + thickness/2`, constructs inward-facing planes with normals +Y and
−Y, and calls the standard `Geometry.Solids.SolidBetweenPlanes` MT. That MT
instantiates `ClipSolidByPlane` twice. Open CASCADE intersects the actual wing
with the two directed half-spaces and closes the resulting cut faces. There
is no separately reconstructed rib airfoil or wing-specific Python rule.

At the saved wing defaults, the rib occupies Y = −2.52…−2.48 m and has native
volume **0.0200104337 m³** and four faces. Kernel bounds include approximately
0.1 micrometre edge tolerance. Change station to −1 m to move the cut, or
thickness to 0.08 m to widen it. A cut entirely outside the wing fails with
an empty-intersection diagnostic. Near a wing end, the intersection is limited
by the wing boundary and can be thinner than the requested slab.

The planes remain typed MT values exposed on Rib's outputs and visible in its
node graph; this change does not introduce a 3D plane-glyph renderer.

## A wing with a collection of ribs

Open **SplineWing → WingWithRibs**. The modelling view has three MT instances:
`wing`, `stations` (`Collections.LengthSeries`) and `ribs` (`Collections.Loop`).
The default is six separate closed ribs cut from the shared left-wing solid.
`ribCount` and `ribThickness` are configurable alongside the six wing controls.

The MT computes half-span spacing as `span / 2 / (ribCount + 1)`, leaves one
equal gap at root and tip, and generates ordered negative-Y stations. Each
loop item is the explicit Length pair `[station, thickness]`.
`RibFromStationThickness` names those values and calls the existing two-plane
`Rib` MT; the selected method is bound once to the shared wing solid.
The spacing check rejects overlapping ribs. The wing is evaluated once and
remains hidden by default. Show **wing** in 3D to inspect its relation to the ribs.

The generic component is now named `Collections.Loop<T,R>`. Old `Map` names
are hidden compatibility wrappers; their execution delegates to Loop.
New MT signatures use `input`, including scalars, lists and geometry values.
Existing `input ... cardinality [...]` geometry connections remain supported,
and older `value` declarations remain readable. Port names such as `.value`
have not changed. Archived projects were not rewritten.

## Scripted version of the same ribbed wing

Open **SplineWing → WingWithRibsScripted** to compare with `WingWithRibs`.
The same eight controls and public outputs are retained, but station placement,
rib instantiation and result collection are written directly in `algorithm`:

```mt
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

This version calls `Rib` directly, with no `Collections.Loop`, LengthSeries
instance or method adapter. The wing is still constructed once; each rib still
uses two native plane cuts of that solid. Defaults produce six ribs, and the
same spacing check prevents overlap. Scripted statements remain in source;
the actual `Rib` module is declared within the loop's scope.

Inside `algorithm`, use local names such as `wing.solid` and `stationSpacing`.
Loops and branches can read names from enclosing scopes. Keep `inputs.*` and
`outputs.*` explicit, and qualify public output mappings in `methodSignature`
with `algorithm.*`. An explicit root path is still appropriate when a nested
declaration shadows the root name. Diagram annotations retain their full IDs.

## Visibility in MT

Any executable canonical MT can set display properties in its algorithm:

```mt
module Geometry.Surfaces.RuledSplineSurface surface1;
// Bind surface1's normal modelling inputs here.
surface1.visibility = false;          // All its public geometry outputs.
surface1.surface.visibility = true;   // One named geometry output.
outputs.skin.visibility = false;      // This class's public output.
```

Settings accept Boolean expressions, including configured Boolean inputs.
They also apply to a typed geometry `let` value or nested geometry list;
the whole list is affected. Caller/class-output settings override child settings.
The default is visible. Hiding geometry preserves computation, downstream
connections, native topology and measurements. Scalars cannot have visibility.
No additional node or input port is invented for a display property.

Use **Visible outputs** in 3D to edit `outputs.<name>.visibility` in the current
MT draft. Inspect MT source, save, reopen and confirm the same visibility.
These edits support Undo/Redo and leave diagram positions intact. A list checkbox
controls its entire public output; it does not create per-element assignments.

## What to test

1. Change span to 14 m and sweep to 35°. The left tip should move to Y = −7 m and
   leading-edge X ≈ 4.90145 m.
2. Change only upperStrength to 0.8: the upper profile becomes fuller and the
   lower section curve stays identical. Change lowerStrength independently.
3. Open HalfWing, then TangentAirfoilProfile in Node modeller. Inspect the
   actual root/tip and upper/lower SplineCurve calls and their MT bindings.
4. Change rootChord to 4 m: the root enlarges while the tip stays unchanged.
   Change tipChord to 0.8 m to adjust taper independently.
5. Save parameter/layout changes, reload, and check that geometry is reproduced.
6. Inspect the solid: the saved 10 m / 30° / 3 m / 2 m / 0.5 / 0.35 settings
   produce **2.5346527778 m³**, four faces and zero free edges. Removing a cap
   from the MT face list must fail closure instead of returning a solid.

Automated checks: `python -B -m unittest tests.test_spline_wing tests.test_closed_surface_solid` covers native
endpoint derivatives, separate strength changes, placement, graph instances,
source-driven chord changes, and save/reopen geometry/layout equivalence.
The solid suite also checks an unrelated six-face box of volume 24 m³, exact
wing volume from an independent polynomial integral, and rejection of missing
caps, gaps, duplicate faces, disconnected shells and mesh-only input.
`tests.test_wing_rib_visibility` additionally checks generic box cuts, exact rib
volume from a polynomial integral, plane placement, source-driven station and
thickness, empty cuts, Boolean typing, nested lists, alias/cache isolation,
source draft/save/reopen visibility and node-layout persistence.

## Limits

The left wing and its rib are closed native solids. The new operation supports
directed plane intersections retaining exactly one solid. Disconnected results,
arbitrary mesh cutting, Boolean fusion, twist and aerodynamic analysis remain
unsupported by this example.
ClosedSurfaceSolid accepts native face topology from the supported face
operations; it cannot turn an arbitrary preview mesh into a solid, fill missing
faces, join disconnected shells, or fuse separate solids. It is an editable geometric
airfoil, not a NACA or validated flight profile. SplineCurve's native typed
path currently supports exactly two endpoints and explicit tangent vectors;
multi-point/closed/tangency-plane modes remain unsupported. Use
InterpolatedCurve for unconstrained multi-point interpolation.

SplineCurve now declares `points` as an explicit `List<Point>` typed input.
Any old recipe connecting separate Point objects to its former cardinality
input needs migration to an ordered value binding such as `[start.point, end.point]`.

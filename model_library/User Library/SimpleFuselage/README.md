# SimpleFuselage

After an update that adds geometry operations such as ArcCurve or
ThickenSurface, stop and restart the LOOM backend before reloading the MT file.
Refreshing the browser loads MT files again but does not reload Python runtime
code. Run one backend per port; the Windows server now reserves its port
exclusively so an older process cannot share it with the updated backend.

Open **User Library → SimpleFuselage → SimpleFuselage** in LOOM, then use
**Configure** or **3D**. `SimpleFuselage_tutorial.html` in this folder explains
every file statement by statement.

A deliberately simple fuselage for teaching. The body is built the same way as
SplineWing: sections, ruled skins between them, planar caps, and
`ClosedSurfaceSolid` to sew the faces into one native solid. The sections are
exact half circles (`Geometry.Curves.ArcCurve`). Frames and stringers are bands
and strips of that skin, thickened inward with `Geometry.Solids.ThickenSurface`,
so they follow the skin from the nose to the tail.

| Public control | Default | Meaning |
|---|---|---|
| `length` | 12 m | Nose (X = 0) to tail (X = length). |
| `radius` | 1 m | Cabin radius. |
| `noseLength` | 2.5 m | Length of the nose taper. |
| `tailLength` | 4 m | Length of the tail taper. |
| `tailRadius` | 0.2 m | Radius of the tail section. |
| `tailUpsweep` | 0.6 m | Height of the tail section's centre above the cabin axis. |

X runs aft along the fuselage, Y sideways, Z up: the same axes as SplineWing.
The nose radius is fixed in the MT at a quarter of the cabin radius.

## The sections are in the same file

`SimpleFuselage.mt` holds all four sections (nose, cabin front, cabin aft,
tail) as three lists, one value per section:

```mt
let List<Length> positions = [0 m, inputs.noseLength, inputs.length - inputs.tailLength, inputs.length];
let List<Length> radii = [noseRadius, inputs.radius, inputs.radius, inputs.tailRadius];
let List<Length> heights = [0 m, 0 m, 0 m, inputs.tailUpsweep];
```

A `for each` loop turns each entry into a round section: a centre point, the
plane across X through it, and two `ArcCurve`s, both from the left side
(180 deg) to the right side, one over the top (to 0 deg) and one under the
bottom (to 360 deg). A second loop makes one upper and one lower
`RuledSplineSurface` between neighbouring sections; two `PlanarSplineFace`
caps close the ends; `ClosedSurfaceSolid` sews the eight faces.

The three lists are also outputs of `SimpleFuselage`: the frames and stringers
read them to find the skin.

## Two new Standard Library classes

- `Geometry/04Curves/ArcCurve.mt`: an exact circular arc of `radius` around
  `centerPoint` in `plane`, from `startAngle` to `endAngle`. Angles follow
  `CircleProfile`: for a plane facing +X, 0 deg is +Y and 90 deg is +Z. The arc
  turns from start towards end without wrapping. The result is a
  `SplineCurve`, so ruled faces, planar faces and sewing accept it.
- `Geometry/06Solids/ThickenSurface.mt`: gives open faces that join into one
  sheet a wall of `thickness`, grown towards `towardPoint`. The point must be
  on the same side of every face.

## Files, in teaching order

| File | Shows |
|---|---|
| `SimpleFuselage.mt` | The body: lists of sections, two `for each` loops, caps, one solid. |
| `FuselageWithFrameBuilt.mt` | One ring frame built face by face (`library/RingFrameBuilt`): the principle. |
| `FuselageWithFrame.mt` | The same frame as a thickened band of skin (`library/RingFrame`): the tool. |
| `FuselageWithFrames.mt` | Frames from the nose to the tail with `LengthSeries` and `Collections.Loop` (adapter `library/RingFrameFromItem`). |
| `FuselageWithFramesScripted.mt` | The same frames written directly as a `for each` loop. |
| `FuselageWithStringer.mt` | One stringer from the nose to the tail (`library/Stringer`). |
| `FuselageStructure.mt` | Frames and stringers together; heavier frames near the wing with `if … then … else`. |

Library:

- `SectionAt.mt`: the radius and centre height of the skin at any station
  (a straight-line interpolation of the lists, exact because the skin is
  ruled).
- `RoundSection.mt`: one round section (two arcs), as in `SimpleFuselage`.
- `RingFrameBuilt.mt`: outer and inner `RoundSection` at the front and back
  faces; ruled faces from outer to inner make the flat faces, ruled faces from
  front to back the rims; `ClosedSurfaceSolid` sews the eight faces.
- `RingFrame.mt`: the band of skin from station − thickness/2 to
  station + thickness/2 (two ruled faces), thickened inward by `depth`.
- `Stringer.mt`: a strip of skin from `angle − half` to `angle + half` at
  every section (one `ArcCurve` each), ruled faces between them, thickened
  inward by `depth`. The strip has the same angle everywhere, so it lies
  exactly on the skin; it is `width` wide at the cabin radius and narrower in
  the nose and tail.

A ring cannot be cut from the body with planes, as SplineWing's ribs are:
planes only remove convex pieces, and LOOM has no Boolean difference.

## What to test

All values below were produced by LOOM's evaluator at the saved defaults.

1. **SimpleFuselage**: one closed solid with 8 faces and volume
   **25.9089764 m³**. Each segment is π · L · (r₀² + r₀r₁ + r₁²) / 3:
   π · (1.09375 + 5.5 + 1.6533333).
2. **FuselageWithFrame** and **FuselageWithFrameBuilt** at 6 m: 8-face rings
   of **0.0193019 m³** = π · (2rd − d²) · t with r = 1, d = 0.08, t = 0.04.
3. Move both to 1 m (nose). Built: 0.0102542 m³, the radial formula with
   r = 0.55. Thickened: 0.0107411 m³, because its depth is measured along the
   skin's normal, which is slanted in the taper. At 11 m (tail): 0.0072382 and
   0.0074314 m³.
4. **FuselageWithFrames** and **FuselageWithFramesScripted**: fifteen rings,
   0.75 m apart, identical in both files: 0.0091667 m³ at the nose,
   0.0193019 m³ in the cabin, 0.0064008 m³ at the tail.
5. **FuselageWithStringer**: a 14-face solid from x = 0 to x = 12 m
   (0.0138334 m³ at 90 deg).
6. **FuselageStructure**: the two frames nearest 0.45 · length doubled to
   0.0386039 m³, and 12 stringers from nose to tail.
7. Set `tailUpsweep` to 0 m: the volume stays 25.9089764 m³. Moving a section
   up shears the tail; every cut across X is still the same circle.
8. Set `noseLength` and `tailLength` to 6 m each: the `check` refuses it.

## Limits

The body is faceted along its length: ruled faces join the sections with
straight lines, so the nose and tail are cones, not smooth domes. Frames and
stringers are plain rings and strips, not profiled sections, and where they
cross they simply overlap. `ThickenSurface` refuses walls thicker than a
radius of curvature or folds it cannot offset; RingFrame and Stringer also
`check` that `depth` is smaller than the local radius. There are no windows,
doors or floor yet.

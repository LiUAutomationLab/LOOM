# Geometry MT Classes

Recommended structure:

```text
01Interfaces/
02Points/
03Planes/
04Curves/
05Profiles/
06Solids/
07Operations/
08Boolean/
09Assembly/
10Surfaces/
Fixtures/
```

Geometry MT files declare reusable geometric operations and compositions. Model-specific assemblies and placement laws belong in the calling MT.

[`Fixtures`](Fixtures/README.md) contains MT-authored supports, locators, clamps,
mounting components and bases. The `BIWFixtures` user project supplies the product
geometry and contact frames for three representative body-in-white cases.

A geometry interface is a reusable composite contract. It may contain a point, plane, profile, direction, surface, or several related geometric objects. Those fields are bound as one connection. Placeholder values document the contract; they do not imply that this runtime can evaluate an isolated class. Input-dependent methods require explicit connections for a numeric preview.

Every reusable geometry construction class has an explicit `methodSignature` for the node editor, alongside its bundled interface contracts. The signature has one primary output; additional named outputs can be exposed separately. Ordered collections and optional inputs retain their cardinalities. Interface definitions and examples are not selectable construction methods.

Examples compose primitives into connected model definitions. `CrossSectionGenerator` transforms a supplied profile; a rectangle belongs in an example or `RectangleProfile`. `SplineProfileExample` composes two boundary splines without claiming a NACA definition.

LOOM evaluates supported points/lines/planes, native interpolated curves, polygon extrusions, bilinear/planar faces, circular lofts, spheres and cylinders. Support is operation-specific: a declaration alone is not execution evidence. General Boolean operations and arbitrary profile lofts are not supplied by those implementations.

Current MTs use `methodSignature`, `configuration`, and one `algorithm` block with direct module instances and expressions. Parameters and modelling intent belong in MT; native backend adapters construct the supplied geometry. Older geometry/composite forms remain readable where supported.

`SplineCurve` has a typed `List<Point>` input and produces a native two-endpoint cubic Hermite spline when explicit tangent vectors/strengths are supplied. Strength scales derivative magnitude by endpoint chord length. Multi-point, closed and tangency-plane spline modes are unsupported. `InterpolatedCurve` supports native unconstrained multi-point interpolation.

`TangentAirfoilProfile` authors two SplineCurve calls in MT; `RuledSplineSurface` constructs an open native face between two supplied spline boundaries. `PlanarSplineFace` caps an explicitly ordered and oriented planar spline boundary. `ClosedSurfaceSolid` sews explicitly supplied native faces, requires one closed connected shell without free/non-manifold edges, and returns a valid positive-volume solid. It does not invent missing faces or fuse separate solids. See `User Library/SplineWing` for the capped left-wing example; this is a geometric construction, not an aerodynamic model.

`ClipSolidByPlane` intersects an exact native solid with a caller-supplied directed
plane half-space and retains exactly one valid closed solid. `SolidBetweenPlanes`
is an ordinary MT composition of two such calls; opposing inward normals define
a slab. `User Library/SplineWing/library/Rib.mt` supplies the two planes and
`WingWithRib.mt` demonstrates a solid rib cut from the actual saved wing.

Geometry visibility is a Boolean presentation property in `algorithm`, for example
`surface1.visibility = false;`, `surface1.surface.visibility = true;`, or
`outputs.skin.visibility = false;`. It applies to geometry and geometry lists;
hidden values remain available to downstream modelling. 3D visibility checkboxes
edit these settings in the MT draft, with normal Save and Undo/Redo semantics.


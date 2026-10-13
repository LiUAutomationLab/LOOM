# Standard Library audit — 13 October 2026

Scope: the 72 Standard Library MT files. User Library models were not edited.
The modeling backend, UI, and proposed database/agent architecture were not changed.

This report records the audit before the subsequent knowledge-index milestone.
That milestone moved thirteen examples into `User Library/Examples`, leaving
59 shared definitions in Standard Library, and added the derived SQL/KG index.

## Repairs and completed definitions

| Area | Classes | Change |
| --- | --- | --- |
| Missing construction contracts | FollowAngleLine, GuideCurve, CrossSectionGenerator, ProfileProjector, VolumeSplitter, BooleanDifference, BooleanIntersection, BooleanUnion | Added explicit geometry/value inputs, cardinalities, and a primary output in `methodSignature`. CrossSectionGenerator also exposes its transformed-plane output. |
| Spline output types | SplineCurve, GuideCurve | Use `SplineCurve` consistently for spline outputs. The previous SplineCurve signature used the broader `Curve` type, causing the isolated template to select an incompatible Arc output. |
| Plane selection | StandardPlane | Standardized the value input and parameter on `PlaneSelection`, with the quoted default `"XY"`; corrected the description to XY/XZ/YZ. |
| Parameter type agreement | Parameterization | Changed its normalized parameter to `Ratio`, matching the signature and its [0, 1] domain. |
| Missing exported facts | PointOffset, PlaneThroughPoint, ClosedProfile | Bound the generated point, exported the generated plane, and bound the fitted profile plane. |
| Collection result interfaces | VolumeSplitter, GeometryAssembly, GeometryGroup | Added exposed result interfaces and bound their collection fields to the produced outputs. |
| Example result connection | PointLineExample | Declares `segment` as its output, matching its actual constructed object. |
| Example result connection | RectangleCrossSectionExample, SplineProfileExample, GuidedLoftExample | Explicitly bind the declared result to the final construction output. |
| Spline boundary consistency | SplineProfileExample | Forward leading-edge tangency to the lower spline's ending point as well as the upper spline's starting point. |
| Loft input consistency | GuidedLoftExample | Use the `profilePlanes` collection constructor declared by ProfileSetInterface. Position the tip plane at x = 8 m consistently with its anchor, and remove the claim that the current runtime realizes a visible solid. |
| Reused component bounds | Bookshelf | Limit shelf spacing to 1 m and derived leg height to 3 m, respecting the reused Leg class's maximum height. Defaults remain unchanged. |
| Unused request parameter | FurnitureProductionExample | Forward `robotCount` into the implementation request. |

Twenty-two MT classes were edited. Geometry, Analysis, Optimization, and
Production READMEs were updated to state the current execution boundaries.

## Validation

- All 72 Standard Library files pass identity, summary, local-frame,
  configuration-reference, and Standard Library class-reference checks.
- All 27 reusable geometry methods have explicit, consistent signatures.
- Required fields in exposed geometry interface contracts have bindings.
- All Standard Library workspaces open and their recipes pass validation;
  evaluation produces either supported geometry or explicit unresolved/unsupported
  warnings, without invalid-recipe errors.
- Existing point/line coordinates and edges are unchanged in the 71 Standard
  Library files that evaluated successfully before the audit.
- The complete Python test suite passes: 117 tests, including seven new
  Standard Library regression tests in `tests/test_standard_library.py`.
- Git whitespace checks pass. User Library files have no changes.

The workspace loader now exposes 28 models/method templates and 44
definition-only classes, compared with 20 and 52 before the audit.

## Intended boundaries

Interface placeholders and unresolved template inputs are valid declarations;
they were not replaced with invented geometry. Engineering classes can describe
physical structure without a geometric realization.

Spline, transformed-profile, surface, solid, and Boolean operations still need
a CAD execution adapter. The three legacy profile/solid examples now declare
their result bindings correctly but remain definition-only in the current
workspace loader. Their source uses legacy interface-bundle constructions.

Analysis, optimization, and production request files retain their declared
mock/web implementation labels. These labels do not provide solvers, controllers,
simulations, or optimization algorithms. Those are backend capabilities beyond
an MT library-definition repair.

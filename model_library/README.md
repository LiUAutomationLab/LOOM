# Model Library

`Standard Library` contains shared MT definitions grouped by domain:
Geometry, Engineering, Analysis, Optimization, and Production. `User Library`
contains one folder per user project. The GUI mirrors these Windows folders.

Example folders have moved out of Standard Library into `User Library/Examples`.
For example, `Examples.Geometry.PointAndLine.PointLineExample` references the
shared `Geometry.Points.PointXYZ` and `Geometry.Curves.TwoPointLine` definitions.
Examples are scoped to their own user project; they do not become shared classes.

The derived SQL/KG index starts with `DescriptorReview` and `Examples`. Existing
other user projects are excluded from knowledge queries; newly added projects
are registered automatically. MT source files remain authoritative.

The root folder names are not part of MT class names. Numeric prefixes on
subfolders are also omitted. Thus
`Standard Library/Geometry/02Points/PointXYZ.mt` defines
`Geometry.Points.PointXYZ`, and `User Library/house/Components/RibFrame.mt`
defines `house.Components.RibFrame`.

The app scans `.mt` files to build its passive method catalog. It does not copy
standard classes into projects just because a project references them. A new
project starts with an empty `library` subfolder. New MT file and Import CPACS
create a matching project folder by default; an existing project can be chosen
explicitly. They place project models at the project root; reusable classes and 3D-created
groups are written to `library`. For example,
`User Library/MyProject/library/WingRibs.mt` is referenced as
`MyProject.library.WingRibs`. Imported CPACS wireframes use standard point and
line methods.

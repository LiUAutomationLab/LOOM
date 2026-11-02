# Model Library

`Standard Library` contains shared MT definitions grouped by domain:
Collections, Geometry, Engineering, Analysis, Optimization, and Production. `User Library`
contains one folder per user project. The GUI mirrors these Windows folders.

Start with `User Library/B2SimpleTruss/B2SimpleTruss.mt`. B1–B5 are the active
benchmark projects; SaddleRoof contains additional space-frame/diagrid demos.
Earlier examples are archived under `User Library/old`. User definitions retain
their project namespaces; they do not become shared Standard Library classes.

The derived SQL/KG index enables the active benchmark and demonstration projects
and follows their explicit dependencies. Newly created projects are registered
automatically. Archived projects are not the default chat reference set.
MT source files remain authoritative. See the root [student guide](../README.md)
for installation, model editing, backups and updates.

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

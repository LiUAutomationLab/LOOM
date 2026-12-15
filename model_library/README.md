# Model Library

`Standard Library` contains shared MT definitions grouped by domain:
Collections, Geometry, Materials, Engineering, Analysis, Optimization, Production,
Robotics, Mechatronics, Systems and Documents, plus `Specs` (JSON rule tables, not
classes). `User Library` contains one folder per user project. The GUI mirrors these
Windows folders.

The collection classes are grouped the same way: Inputs, Outputs, Sequences (Range,
Series, stations), Lists (including Count and CountItems), Maps (Map, LegacyMap),
Math, Comparison, Logic and Grids, so `Collections.Sequences.Range` and
`Collections.Maps.Map`.

The geometry classes are grouped by what they make: Interfaces, Points, Planes, Curves, Profiles, Solids, Operations, Boolean,
Assembly, Surfaces, Sketches, SheetMetal (flanges, hem, miter flange, jog, rip, vent, slot, tab, flat pattern), Weldments and Joints
(rigid, revolute, slider, cylindrical). Their numeric prefixes are not part of the class names (`Geometry.SheetMetal.BaseFlange`).

Start with `User Library/B2SimpleTruss/B2SimpleTruss.mt`. B1–B5 are the active
benchmark projects included in the User Library. User definitions retain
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
project starts with an empty `library` subfolder. New MT file makes a part, an
assembly or a document: a draft in a folder of its own unless a project is
chosen. Project models sit at the project root; reusable classes and 3D-created
groups are written to `library`. For example,
`User Library/MyProject/library/WingRibs.mt` is referenced as
`MyProject.library.WingRibs`.

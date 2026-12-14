# Geometry MT Classes

```text
01Interfaces/   reusable composite contracts (a point and a direction, a plane and a profile, ...)
02Points/       points by coordinates, offset, on curves, faces and planes, at vertices; grids and bolt circles
03Planes/       standard, offset, angled, through-a-point and on-a-face reference planes
04Curves/       lines, arcs, splines, polylines, axes, divided, fitted, projected and intersection curves
05Profiles/     closed sections: circles, rectangles, polygons, NACA aerofoils, sections at stations
06Solids/       primitives, extrusions, revolves, lofts, sweeps, pipes, tubes, ribs, SubD solids
07Operations/   fillets, chamfers, holes, shells, drafts, patterns, mirrors, placement, splits, materials and appearance
08Boolean/      union, difference, intersection
09Assembly/     components, groups, mates, glue and exploded views; space frames and skeletons
10Surfaces/     lofted, ruled, swept, filled and offset surfaces, thickening, trimming, meshes and point clouds
11Sketches/     Sketch: points, lines, arcs, circles and splines with constraints and dimensions, on a plane
12SheetMetal/   flanges, hems, jogs, bends, reliefs, forming tools, louvres, flat patterns
13Weldments/    structural members, gussets, end caps, base plates, weld beads
14Joints/       rigid, revolute, slider, cylindrical, ball, planar, screw and gear joints; mates, grounding, motion
15Hardware/     ISO screws, nuts, washers, threaded rods and tapped holes; the hole wizard and fasteners in holes
16Decals/       images and canvases on faces
17Pipes/        routes, runs, fittings, tees, reducers, flanges and ports
18Cables/       cable runs, harnesses and their segments
19Import/       STEP, IGES, BREP and document import; PCBs from Gerber files
```

Geometry MT files are backend-neutral recipes. They declare operations, arguments, required interfaces, outputs, constraints, and configuration parameters. They contain no engineering block and no aircraft/furniture terminology.

A geometry interface is a reusable composite contract. It may contain a point, plane, profile, direction, surface, or several related geometric objects. Those fields are bound as one connection. Input-dependent methods require explicit connections for a numeric preview.

Every reusable geometry construction class has an explicit `methodSignature` for the node editor, alongside its bundled interface contracts. The signature has one primary output; additional named outputs can be exposed separately. Ordered collections and optional inputs retain their cardinalities. Interface definitions and examples are not selectable construction methods.

MT Studio evaluates these classes with its native Open CASCADE kernel (through OCP): points and lines, planes, sketches, profiles, curves, surfaces, solids and Boolean operations produce exact geometry that can be exported to STEP. Which operations exist, and what each one does not support yet, is listed in the kernel roadmap. A class being listed here does not by itself prove that every combination of its inputs evaluates; the examples in the User Library are the tested uses.

The `geometry` block is the recipe. Optional backend implementation blocks provide only operation-specific translation hints that cannot be expressed generically. Web Application controls are derived from configuration metadata, not repeated in a Three.js block.

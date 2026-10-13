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
```

Geometry MT files are backend-neutral recipes. They declare operations, arguments, required interfaces, outputs, constraints, and configuration parameters. They contain no engineering block and no aircraft/furniture terminology.

A geometry interface is a reusable composite contract. It may contain a point, plane, profile, direction, surface, or several related geometric objects. Those fields are bound as one connection. Placeholder values document the contract; they do not imply that this runtime can evaluate an isolated class. Input-dependent methods require explicit connections for a numeric preview.

Every reusable geometry construction class has an explicit `methodSignature` for the node editor, alongside its bundled interface contracts. The signature has one primary output; additional named outputs can be exposed separately. Ordered collections and optional inputs retain their cardinalities. Interface definitions and examples are not selectable construction methods.

Examples compose primitives into connected model definitions. `CrossSectionGenerator` transforms a supplied profile; a rectangle belongs in an example or `RectangleProfile`. `SplineProfileExample` composes two boundary splines without claiming a NACA definition.

MT Studio executes the supported point/line and authored composite subset. Spline, profile transformation, surface, solid, and Boolean operations remain backend-neutral declarations awaiting a CAD adapter. The three legacy profile/solid examples have explicit final-output bindings but remain definition-only in the current workspace loader. `RectangleProfile2` provides an executable four-point/four-line rectangle preview. Completing a method contract does not add a CAD execution backend.

The `geometry` block is the recipe. Optional backend implementation blocks provide only operation-specific translation hints that cannot be expressed generically. Web Application controls are derived from configuration metadata, not repeated in a Three.js block.

Learning examples now live in `User Library/Examples/Geometry`, with namespaces
such as `Examples.Geometry.PointAndLine.PointLineExample`.


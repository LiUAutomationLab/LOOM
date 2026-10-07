# Geometry MT Classes

Recommended structure:

```text
01Interfaces/
  01References/
  02Attachments/
02Points/
03Planes/
04Curves/
05Profiles/
06Solids/
07Operations/
08Boolean/
09Assembly/
10Examples/
```

Geometry MT files are backend-neutral recipes. They declare operations, arguments, required interfaces, outputs, constraints, and configuration parameters. They contain no engineering block and no aircraft/furniture terminology.

A geometry interface is a reusable composite contract. It may contain a point, plane, profile, direction, surface, or several related geometric objects. Those fields are bound as one connection. Default placeholder geometry makes an isolated class previewable; once a compatible connection is made, the connected provider overrides the placeholder fields.

Examples compose primitives into complete, visualizable models. `CrossSectionGenerator` should be a generic profile-generation contract or operation; a rectangle cross-section belongs in an example or `RectangleProfile`. A two-spline closed profile belongs in an example such as `SplineProfile`, not a falsely named NACA class.

The `geometry` block is the recipe. Optional backend implementation blocks provide only operation-specific translation hints that cannot be expressed generically. Web Application controls are derived from configuration metadata, not repeated in a Three.js block.


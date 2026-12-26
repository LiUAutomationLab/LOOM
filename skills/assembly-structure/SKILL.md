---
name: assembly-structure
description: Organise an assembly from parts: one grounded base part, every part drawn at its own origin (in its own file, or as a named Component in a small one-file example), repeats by a loop, parts made in context, a true parts list. Use when building or reorganising an assembly: choosing the base, part files, components, repeated parts, sub-assemblies, or a layout-driven (top-down) design. Not for how two parts touch (assembly-mating), bolts and screws (fasteners-and-standard-parts) or checking a finished assembly (assembly-checks).
when: [assembly, assemblies, assemble, assembly from parts, sub-assembly, subassembly, components, component, parts list, bill of materials, bom, base part, grounded, in context, top-down, bottom-up]
tools: [assembly.state, assembly.attach, assembly.place, assembly.repeat, assembly.group, assembly.ungroup, assembly.explode, part.component, mt.describe_class, mt.find_class, mt.find_usage, draft.insert, draft.state, draft.verify, draft.measure, skill.read]
checks: [model.builds, assembly.mates, geometry.interference]
kinds: [assembly]
uses: [assembly-mating, part-modelling]
---
# Organising an assembly

What an engineer reads from an assembly: which parts there are, how many of each, which one everything hangs on, and how each sits
on the next. Build it so the tree says exactly that.

## The method

1. **Choose the base part**: the one the product is built on (a frame, a board, a housing). Draw it where it stays and wrap it in
   `Geometry.Assembly.Component` (`solids`, `name`, `grounded = true`).
2. **Each other part at its own origin**, the face it mates by at the origin, its axis along Z. In a project: one file per part in
   its folder for parts, brought in by its class (`module Project.Parts.Made.Leg leg;`, or `Project.library.Leg` in a project that has a `library` folder). In one file: build the body, then a Component with a `name` (the
   name is what the parts list and the balloons show). Never draw a part where it will sit.
3. **Parts give frames**: the part others sit on gives a `Geometry.Joints.JointOrigin` per place, worked out from the same
   parameters as its feature, so the frames follow the feature.
4. **Mate each part** onto the part it really touches with one `Geometry.Joints.OriginJoint` (skill assembly-mating).
5. **Repeats by a loop, not copies**: draw the part once, then `for each i in range(4) { ... }` holding a PointXYZ, a JointOrigin
   on the parent, a Component and an OriginJoint (the worked example's four legs). The parts list counts them (Leg x4).
6. **In context** only where a shape really is another part's (a liquid from a bottle's inside, a gasket from a flange): take that
   geometry as an input; it needs no mate.
7. **Fasteners** go in their holes and need no mate (skill fasteners-and-standard-parts).
8. **Layout-driven (top-down)**, when the parts' shapes come from where they sit (a bike or scooter frame): a layout of points places
   every part, which reads "on layout" and needs no mate. Do not both place a part on the layout and mate it.
9. **Material and colour on each different part**, put on the body before its Component: AssignMaterial, and BodyAppearance where the part
   is painted or moulded, so two parts that touch never look alike (skill colours-and-materials).
10. **Sub-assemblies** when some parts belong together and go in as one (a wheel with its axle): mate them first, then
   `assembly_group(parts=["axle", "wheel"], name="WheelSet")` puts them, with their mates, in a file of their own. `assembly_ungroup` takes
   one apart again. An exploded view to show how it goes together: `assembly_explode`; it leaves the model as it is.

Detail (how the Browser reads components, what not to do, the FoldingScooter, RoadBike and ChessSet cases):
`skill_read assembly-structure` with `reference=detail`.

## Mistakes to avoid

- Every part drawn in assembly coordinates and nothing mated: the tree says nothing about how it goes together.
- Copies placed one by one with typed coordinates (the old ChessSet: 242 steps, 32 typed moves): one part, a frame per place, a loop.
- Several parts as plain solids in one file with no Component: the parts list cannot count them and `assembly.mates` sees no parts.
- No base part, or the base moved by a joint without a ground.

## Check before you finish

Run each with `draft_measure` (the same tool is `measure` in the Chat; either name works); a person can rerun them with `/mates` and `/clash`.
- `assembly.mates`: 0 issues, one base, the counts you expect (its `parts` note: fixed, mated, in context, in hole).
- `geometry.interference`: 0 overlaps. `model.builds`: no warnings.
- Change the base part's main size and see the others follow.

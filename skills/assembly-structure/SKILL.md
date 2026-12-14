---
name: assembly-structure
description: Organise an assembly from parts: one base part, every part drawn at its own origin in its own file, named components, repeats by loop, parts made in context, a true parts list. Use when building or reorganising an assembly from parts: choosing the base, part files, components, repeated parts, sub-assemblies, or a layout-driven (top-down) design.
when: [assembly, assemblies, assemble, assembly from parts, sub-assembly, subassembly, components, component, parts list, bill of materials, bom, base part, grounded, in context, top-down, bottom-up]
tools: [mt.describe_class, mt.find_class, mt.find_usage, draft.insert, draft.state, draft.verify, draft.measure, skill.read]
checks: [model.builds, assembly.mates, geometry.interference]
uses: [assembly-mating, part-modelling]
---
# An assembly from parts: base, parts at their own origins, components, repeats

An assembly is a list of parts and how they are held: what an engineer reads from it is which parts there are (the parts list), how
many of each, which one everything hangs on, and how each sits on the next. Build it so the tree says exactly that.

## The method

1. **Choose the base part**: the one the product is built on (a frame, a board, a housing, a bottle). It is drawn where it stays and is
   grounded (`Geometry.Assembly.Component` with `grounded = true`, or `Geometry.Joints.Ground`). Every other part is mated onto it or
   onto a part mated onto it.
2. **One file per part, in the project's `library/` folder** (New file > Part, or skill part-modelling), drawn at its **own origin**:
   the place it mates by at the origin (a pin's head underside, a piece's foot, a liner's lower face), its axis along Z. Never draw a
   part where it will sit in the assembly: the CokeBottle's crown was drawn 187.7 mm up in its own file, so its joint had nothing to do.
3. **Parts give frames**: a part that others sit on gives the frames they mate to, as outputs of its file (`output Point lip ...`) or as
   named frames (`Geometry.Joints.JointOrigin`). The frames come from the same parameters as the feature, so they follow it.
4. **Bring the parts in** (`module Project.library.Part name;`), and group what belongs together as a named component
   (`Geometry.Assembly.Component`, `solids`, `name`): a chess piece and its felt pad, a wheel and its tyre. The name is what the parts
   list and the drawing's balloons show. A sub-assembly is a component whose `parent` names the component it sits in.
5. **Mate each part** onto the part it touches (skill assembly-mating): onto a frame that part gives, with the joint that leaves the
   real motion.
6. **Repeats by loop, not copies**: a part drawn once, a frame per place on its parent, and a loop that mates one onto each
   (`for each i in range(n)` holding a JointOrigin, a Component and an OriginJoint). The parts list counts them (Leg x4, Pawn x16).
7. **Parts made in context**: a part whose shape comes from another part (a liquid from a bottle's inside, a gasket from a flange's face,
   a cover from a housing's opening) takes that geometry as an input (`cola.inside = glass.inside`): it follows the other part and needs
   no mate. Use it only where the shape really is the other part's; everything else is drawn on its own.
8. **Fasteners** go in the holes made for them and need no mate (skill fasteners-and-standard-parts).
   **Layout-driven (top-down) assemblies** are the other valid way: the assembly works out a layout first (the axle height, the head
   point, the deck top) and each part is drawn where those values put it, often shaped by them (a fork's legs span from the axle to
   the head). Choose it when the parts' shapes come from where they sit (frames, linkages, a scooter or a bike frame designed from
   its geometry); choose mates when parts are made apart and put together (a pin in a plate, a bottle and its cap). In a layout-driven
   assembly the parts read "on layout": they follow the layout, need no mate, and the layout is the datum. Do not mix the two for one
   part: a part on the layout and also mated is moved twice. A moving joint still belongs on the moving parts (the scooter's fold is a
   RotateJoint about the hinge line, with stops).
9. **Check** (skill assembly-checks): `assembly.mates` 0 issues (its `parts` note lists fixed, mated, in context, in hole), the parts
   list in the Browser has the counts you expect, `geometry.interference` finds no overlap.

## How the Studio reads it

The Browser of an assembly shows Components (each fixed, mated, in context, in hole, placed or free, with its loop count: "Pawn + Felt
x8"), Mates ("whitePawn -> board"), and the Parts list (each part file and how many): all from the same reading as `assembly.mates`
(studio/assembly_mates.py). A part that shows as placed or free is not held the way the real one is.

## What not to do

- Every part drawn in assembly coordinates and nothing mated: the tree says nothing about how it goes together.
- Copies of a part placed one by one with typed coordinates (the old ChessSet: 242 steps, 32 typed moves).
- A part's shape copied by hand from another part (the old cola: the glass's inside retyped as 20 points) instead of made in context.
- One file holding several parts that are made separately: the parts list cannot count them. (In a small one-file example, wrap each
  part in a named `Geometry.Assembly.Component`, as `examples/shelf.mt` does, so it still reads as parts.)
- No base part, or the base moved by a joint without a ground.

## Worked examples

- `examples/shelf.mt`: a shelf. The top is the grounded base (component "Top"), drawn with its underside at the origin; the leg is
  drawn once with its top face as its frame; a loop gives the top a frame at each corner and mates a leg (component "Leg") under each.
  `assembly.mates`: base top, Leg x4 mated, 0 issues. Volume 2880000 mm3.
- `User Library/CokeBottle/`: four part files in `library/`; the glass is the base and gives `inside`, `floor` and `lip`; the cola is
  made in context; the liner and the crown are mated in a chain onto the lip.
- `User Library/FoldingScooter/`: layout-driven. The assembly's layout (deck height, wheelbase, head point) places every part, the
  fork, neck and cockpit are shaped between those points, the cables are made in context between ports, and the column folds on a
  RotateJoint about the hinge line with stops 0..80 deg. `assembly.mates`: 12 parts on layout, 2 in context, 0 issues.
- `User Library/RoadBike/`: mated. The frame is the base (put on its rear axle in the world once); every other part is mated onto a
  frame its parent gives (a JointOrigin on the head tube, the dropouts, the fork ...), so the steering and the wheels turn about them.
- `User Library/ChessSet/` (generated by tools/models/gen_chess.py): the board grounded, a Felt part, each piece and its pad a
  component, a row of the same piece one loop.

## Checks before finishing

- `assembly.mates`: 0 issues, one base part, the counts you expect.
- The Browser's Parts list matches the product's bill of materials.
- Change the base part's main size and see the others follow.

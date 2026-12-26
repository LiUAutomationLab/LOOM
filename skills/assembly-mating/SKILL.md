---
name: assembly-mating
description: Mate the parts of an assembly the way the real ones touch: a grounded base part, then one line per mate (fix, hinge, slide or mate, a named face of each part), never coordinates. Use when parts must be put together: a pin in a hole, a part seated on another, a lid on a box, a wheel on an axle. Not for one solid part (part-modelling), bolts and screws (fasteners-and-standard-parts, they need no mate) or joints with stops that move in use (mechanisms).
when: [mate, mates, mating, mate the parts, mate parts, joint, joints, concentric, coincident, pin in hole, seat on, sits on, assemble parts, put together, fix to, wheel on axle, axle in bracket, bracket bores, seat the bearing, fit wheel axle, wheel onto axle, shaft into bearing]
says: [into the housing, in the housing bore, onto its, in the hole of]
unless: [drill a hole]
tools: [assembly.state, assembly.attach, assembly.place, assembly.repeat, part.component, part.mate, mt.describe_class, mt.find_class, mt.find_usage, draft.insert, draft.apply, draft.state, draft.verify, draft.measure, skill.read]
checks: [model.builds, assembly.mates, geometry.interference]
kinds: [assembly]
uses: [assembly-structure, part-modelling]
---
# Mating parts the way they touch

A mate says how one part touches another: a pin sits in a hole, a lid lies on a box. Written as face onto face it survives every
change (move the hole and the pin follows); written as coordinates it breaks the first time the parent changes. `assembly.mates`
names every part that is not held this way.

## The method

1. **Each part a component**: build each part's body (sketch + extrude), then wrap it: `Geometry.Assembly.Component` (`solids`,
   `name`); the base part (plate, frame, box) gets `grounded = true`. Plain solids are features, not parts: `assembly.mates` then
   has nothing to read. Give it a `material` and a `colour`, so parts that touch never look alike. In a draft `part_component`
   does this in one step. Fix the base with `assembly_place(part="frame", fixed=true)`. `part_mate` only holds a part that is already
   drawn in its place (a brick wall on its plate).
2. **Each part drawn at its own origin**, the place it mates by at that origin: a pin with the underside of its head at z = 0.
3. **One line per mate**, onto the part it really touches, a face of each part by the side it is on in that part's own file (top, bottom,
   front, back, left, right, round for a shaft, wall for the inside of a hole). The word says what motion is left:
   - `fix`: none (glued, pressed, bolted, seated); `hinge`: a turn (a wheel, a lid); `slide`: a slide (a drawer);
   - `mate`: only what the two faces stop; several mates on one part hold together (a pin: round in wall, then bottom on top).
   - `weld a to b size 4 mm;`: two parts held for good by beads where they touch. It moves nothing: mate them first (skill weldment).
   `on` puts flat against flat, `in` round into round. `turn`, `by`, `from` and `to` (stops), `flipped` follow when needed.
4. **Two faces on one side**: name the step that made it (`bracket.rib.top`, for a part with its own file), or write `near (x mm, y mm, z mm)` in the
   part's own coordinates. A wrong name is answered with the faces the part has: copy one.
5. **After the line the part is where it puts it**: outputs, other steps and other mates go on reading `lid.solid` (or `.parts`).
6. **Repeats** (inside `for each`), or a place with no face: the parent gives a frame, a `Geometry.Joints.JointOrigin`, per place and an
   `OriginJoint` joins the part's own frame to it (skill assembly-structure, and `reference=detail`).
7. **Check** (below).

## Mates in MT

    fix   lid.bottom on box.top;                                  // sits fixed; fix lid.bottom on box.top turn 90 deg;
    hinge door.pin.round in frame.barrel.wall turn inputs.open from 0 deg to 110 deg;
    slide drawer.bottom on rail.top along rail.edge(top, front) by inputs.out from 0 mm to 300 mm;
    mate  pin.round in plate.wall;                                // the pin still slides and turns ...
    mate  pin.bottom near (0 mm, 0 mm, 0 mm) on plate.top;        // ... until its head sits down: near says which of two bottoms

Make each in the draft with `assembly_attach`, which writes the line, moves the part and says what the build finds wrong:

    assembly_attach(part="lid.bottom", to="box.top")
    assembly_attach(part="door.pin.round", to="frame.barrel.wall", joint="hinge", start=0, stop=110)
    assembly_repeat(part="wheel", kind="row", count=4, dx="80 mm")        // mate the first one, then repeat it
    assembly_repeat(part="brick", count=4, dx="32 mm", count2=3, dy2="16 mm", colours=["#d23c32", "#2c5a85"])   // a grid of parts of their own
    assembly_state()                                                      // who is held by whom, what still moves, what to change

A line you want to write yourself goes in with `draft_apply(command="module.mate", params={"line": "..."})`. Other ways two faces meet:
`flush with`, `tangent to`, `parallel to`, `square to`, `at 30 deg to`. The long form (a module with picks or frames) still reads.

Which joint leaves which motion (Ball, Planar, Screw, MateSet, AsBuilt ...): `mt.describe_class` shows `leaves:`, and the table is
in `skill_read mechanisms` with `reference=joints`. Only a part with nothing to mate to (the base put in the world) sits at coordinates, by its own bindings:
`cup.placeDx = 100 mm; cup.placeDy = 0 mm; cup.placeDz = 5 mm; cup.placeAngle = 90 deg;` (older files use a
separate `Geometry.Operations.PlaceSolid` that reads it; that form is still read, do not write it). More: `skill_read assembly-mating` with `reference=detail`.

## Mistakes seen in runs

- Both parts built as plain bodies with no Component and no joint (pin-in-plate eval, 2026-12-08): it builds, but `assembly.mates`
  finds no parts. Wrap each part, then mate it.
- A part drawn in place on an `OffsetPlane` at the parent's height (bolted-plates eval): `assembly.mates` reports it placed, not
  mated. Draw it at its own origin and mate it.
- `circle NAME C R` takes the radius: an 8 mm pin is `circle s c 4mm`. A pin twice too thick overlaps its hole.
- TranslateSolid, RotateSolid or typed `PointXYZ` frames where the parent has (or could give) the frame.

## Check before you finish

Run each with `draft_measure` (the same tool is `measure` in the Chat; either name works); a person can rerun them with `/mates` and `/clash`.
- `assembly.mates`: 0 issues; its `parts` note says one base and how many mated. Text only and quick: run it after each mate.
- `geometry.interference`: 0 overlaps (a part mated to the wrong face, or that needs `flipped`, overlaps its parent).
- `model.builds` with no warnings; `geometry.mass` volume is the sum of the parts.
- Change a parameter of the base (the hole's place) and the mated part follows.

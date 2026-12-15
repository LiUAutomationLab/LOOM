# Assembly mating: detail

Moved out of the assembly-mating body (2026-12-09) so the body and its worked example fit a new-assembly run's opening message.

## The method in full

1. **The base part**: the one everything else is measured from (the board, the frame, the glass). It stays where it is drawn: nothing
   moves it, every other part is mated onto it or onto a part mated onto it. If a joint must move it, ground it (`Geometry.Joints.Ground`,
   or `grounded = true` on its Component).
2. **Each part drawn at its own origin**, with the place it mates by at that origin: a pin with the underside of its head at z = 0, a
   chess piece with its foot at 0, a liner with the face that sits on the lip at 0 (skill assembly-structure).
3. **What the part is mated to**. For a face the part has, a mate line names it and no frame is needed (`fix lid.bottom on box.top;`). For a
   repeated part, or a place with no face, **the frame the parent gives**: where the part goes, as a point and an axis that belong to the parent and move with it. Best first:
   - a **named frame**: `Geometry.Joints.JointOrigin` on the parent (`at`, axis `nx, ny, nz`, `name`), from the same parameters that
     shape that feature (the hole's x and the plate's thickness give the hole's frame);
   - a **point the parent's file gives** as an output (`glass.lip`, `glass.floor`): the part publishes the frames others mate to
     (they move with the part's own `placeDx` ... `placeAngle`);
   - a **pick** on the parent's face or edge (`toEntity = "face"` / `"edge"`, Constrain, MateSet): fine for one-off mates, but fragile:
     a pick on a cylinder's seam (angle 0) snaps the seam's straight edge, not the circle; pick the rim a quarter turn away.
   Never a point typed in the assembly (`PointXYZ` of numbers) for a frame the parent already has: `assembly.mates` flags it.
4. **The joint that leaves the real motion**: count what the real contact fixes. Every joint's knowledge says what it leaves
   (`mt.describe_class` shows `leaves:`):

   `fix`, `hinge`, `slide` and `mate` lines are RigidJoint, RevoluteJoint, SliderJoint and Constrain; the others are written as a module.

   | The real contact | Joint | Leaves |
   |---|---|---|
   | glued, pressed, bolted, welded, sits fixed | `OriginJoint` (frame onto frame) or `RigidJoint` | nothing |
   | hinge, wheel on axle, lever on pin | `RevoluteJoint`, or `OriginJoint kind revolute` | a turn about the axis (stops `angleMin..angleMax`) |
   | drawer, piston, slide | `SliderJoint`, or `OriginJoint kind slider` | a slide (stops `offsetMin..offsetMax`) |
   | shaft in a bush that also slides | `CylindricalJoint` | a turn and a slide |
   | puck on a table | `PlanarJoint` | a slide in the plane and a turn |
   | ball and socket | `BallJoint` | a tilt and a spin within a cone |
   | screw, lid on a thread | `ScrewJoint` | a turn that advances by the pitch |
   | several contacts on one part that must all hold | `MateSet` (solved together) or a chain of `Constrain` | what the mates leave |
   | already drawn in place, needs a motion | `AsBuiltJoint` | the motion of its kind |

   Moving joints: skill mechanisms. Fasteners in holes need no mate: the hole places them (skill fasteners-and-standard-parts).
5. **One mate per part**, onto the part it really touches (`parent`): the crown on the liner, the liner on the glass, not everything on
   the base. Then a chain follows: move the glass's lip and the liner and the crown follow.
6. **Repeated parts**: the parent gives one frame per place, and a loop mates one part onto each (a JointOrigin and an OriginJoint
   inside `for each`): the chess pieces on their squares, the four legs under a shelf top (skill assembly-structure).
7. **Check**: `assembly.mates` shows 0 issues (a base, every part mated, in context or in its hole, no mate onto typed coordinates);
   `geometry.interference` shows no overlap; the parts stand where the drawing says.

## Frames in MT (repeated parts, and places with no face)

    module Geometry.Joints.JointOrigin plate;           // the plate, now carrying a frame named "hole"
    plate.solid = plateBody.solid; plate.at = holeTop.point; plate.name = "hole";        // axis nx, ny, nz: default +Z
    module Geometry.Joints.JointOrigin pin;             // the pin, carrying its frame "seat" (its own origin)
    pin.solid = pinBody.solid; pin.at = headUnderside.point; pin.name = "seat";
    module Geometry.Joints.OriginJoint pinInHole;       // frame onto frame: kind rigid (default), revolute, slider, cylindrical ...
    pinInHole.solid = pin.solid; pinInHole.origin = "seat"; pinInHole.parent = plate.solid; pinInHole.parentOrigin = "hole";

A part brought in from its own file (`module Project.library.Pin pin;`) is a component already. When the parts are drawn in the
assembly's own file (a small example, a quick fixture), name each as a component first (`Geometry.Assembly.Component`, `solids`,
`name`, `grounded` for the base) and frame and mate its `parts[0]`: otherwise the Browser and `assembly.mates` see features, not parts.

`flip = true` turns the part's axis against the parent's (two faces put against each other, a leg hanging under a top); `angle` rolls it
about the shared axis (a knight facing across the board); `offset` seats it deeper or higher along the axis.

A part that is meant to sit at coordinates (the base put in the world, a fixture with nothing to mate to) carries its place on its own
module line: `cup.placeDx = 100 mm; cup.placeDy = 0 mm; cup.placeDz = 5 mm; cup.placeAngle = 90 deg;` (turned about the vertical axis
through the origin, then moved; an absent one is 0). One statement per component, no second module. Older files place a part with a
separate `Geometry.Operations.PlaceSolid` that reads it; that form is still read, but do not write it for a new part.

## What not to do

- Move a part into place by coordinates (its `placeDx` ... `placeAngle`, a PlaceSolid in older files, TranslateSolid, RotateSolid or a
  Component's `at`) and leave it unmated when it sits on another part: it does not follow anything.
- Mate onto a point typed in the assembly when the parent has (or could give) the frame.
- Mate everything onto the base when it really sits on another part (the crown on the liner).
- A rigid joint for a part that moves in use, or a moving joint with no stops.
- Two mates that fight (over-constrained): a `fix` plus another mate on the same part. Several `mate` lines that each stop a different
  move are right.

## Worked examples

- `examples/pin_in_plate.mt`: a headed pin in a plate's hole. Two mate lines hold it: the pin's round face
  in the hole, the underside of its head on the plate's top. Change the hole's place or the plate's thickness
  and the pin follows. Volume 15443.0 mm3.
- `User Library/Bottle/Bottle.mt`: the glass gives `lip` and `floor` as outputs; the liner is mated onto the lip, the crown onto
  the liner (offset by its thickness); the cola is made from the glass's inside (in context, no mate). `assembly.mates`: 0 issues.
- `User Library/ChessSet/ChessSet.mt`: the board grounded; each square a frame on the board (a JointOrigin in the loop over the
  squares); each piece and its felt pad a component with its foot as its frame, mated by an OriginJoint (knights turned).


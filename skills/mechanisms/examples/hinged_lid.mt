// expected volume: 299388.0 mm3
// Volume = box 200*120*60 - its cavity (shell 3 mm, open top) 194*114*57 + lid 200*120*5 = 1440000 - 1260612 + 120000 = 299388 mm3, at any lid angle (a joint moves a part, it never changes it).
MT HingedLidBox {
  descriptor { usage Template; }
  naturalLanguage { summary "Skill example (mechanisms): a box with a lid hinged along its back top edge. The box is the base: it is drawn at the origin, nothing moves it, and it is the parent of the hinge. It gives the hinge as a frame of its own (a JointOrigin on its back top edge, axis along the edge). The lid is drawn flat at its own origin with its own frame on its back bottom edge; one OriginJoint kind revolute puts the lid's frame on the box's and leaves one turn, the opening angle, a configuration parameter with real stops 0 (closed, lid on the rim) to 110 deg (open, resting back). A ContactSet keeps the lid from passing through the box while it turns."; }
  methodSignature {
    values configuration;
    output List<Solid> parts source algorithm.parts;
  }
  configuration {
    parameter Length length domain [0.05 m,1 m] default 200 mm;
    parameter Length depth domain [0.05 m,1 m] default 120 mm;
    parameter Length height domain [0.02 m,1 m] default 60 mm;
    parameter Length wall domain [0.5 mm,10 mm] default 3 mm;
    parameter Length lidThickness domain [1 mm,20 mm] default 5 mm;
    parameter Angle opening domain [0 deg,110 deg] default 30 deg;
  }
  algorithm {
    // Base (grounded): the box, drawn at the origin and named as a component (Box). Nothing moves it; it is the parent of the hinge.
    module Geometry.Planes.StandardPlane floor;
    floor.orientation = "XY";
    module Geometry.Sketches.Sketch boxOutline;
    boxOutline.plane = floor.plane;
    boxOutline.entities = ["rectangle edge O #0 #1"];
    boxOutline.dimensions = [inputs.length, inputs.depth];
    module Geometry.Solids.ExtrudeClosedProfile boxBlock;
    boxBlock.profile = boxOutline.profile; boxBlock.plane = floor.plane; boxBlock.distance = inputs.height;
    module Geometry.Operations.ShellSolid boxBody;
    boxBody.solid = boxBlock.solid; boxBody.thickness = inputs.wall; boxBody.open = "top";

    // The hinge as a frame the box gives: on its back top edge, axis along the edge (-X so a positive angle lifts the lid).
    module Geometry.Points.PointXYZ hingeOnBox;
    hingeOnBox.x = 0 m; hingeOnBox.y = inputs.depth; hingeOnBox.z = inputs.height;
    module Geometry.Assembly.Component boxPart;
    boxPart.solids = [boxBody.solid]; boxPart.name = "Box"; boxPart.grounded = true;
    module Geometry.Joints.JointOrigin box;
    box.solid = boxPart.parts[0]; box.at = hingeOnBox.point; box.name = "hinge";
    box.nx = -1; box.ny = 0; box.nz = 0;

    // Moving part: the lid (component Lid), drawn flat at its own origin, with its frame on its back bottom edge (the same axis).
    module Geometry.Sketches.Sketch lidOutline;
    lidOutline.plane = floor.plane;
    lidOutline.entities = ["rectangle edge O #0 #1"];
    lidOutline.dimensions = [inputs.length, inputs.depth];
    module Geometry.Solids.ExtrudeClosedProfile lidPlate;
    lidPlate.profile = lidOutline.profile; lidPlate.plane = floor.plane; lidPlate.distance = inputs.lidThickness;
    module Geometry.Points.PointXYZ hingeOnLid;
    hingeOnLid.x = 0 m; hingeOnLid.y = inputs.depth; hingeOnLid.z = 0 m;
    module Geometry.Assembly.Component lidPart;
    lidPart.solids = [lidPlate.solid]; lidPart.name = "Lid";
    module Geometry.Joints.JointOrigin lidHinge;
    lidHinge.solid = lidPart.parts[0]; lidHinge.at = hingeOnLid.point; lidHinge.name = "hinge";
    lidHinge.nx = -1; lidHinge.ny = 0; lidHinge.nz = 0;

    // The joint: the lid's frame onto the box's; it leaves one turn, the opening, with real stops.
    module Geometry.Joints.OriginJoint lid;
    lid.solid = lidHinge.solid; lid.origin = "hinge";
    lid.parent = box.solid; lid.parentOrigin = "hinge";
    lid.kind = "revolute";
    lid.angle = inputs.opening; lid.angleMin = 0 deg; lid.angleMax = 110 deg;

    // Named positions and the contact check: the lid may not pass through the box.
    module Geometry.Joints.JointPosition closed;
    closed.name = "Closed"; closed.values = ["opening = 0 deg"];
    module Geometry.Joints.JointPosition open;
    open.name = "Open"; open.values = ["opening = 110 deg"];
    module Geometry.Joints.ContactSet noPassThrough;
    noPassThrough.solid = box.solid; noPassThrough.solids = [lid.solid];

    let List<Solid> parts = [noPassThrough.solid, lid.solid];
  }
}

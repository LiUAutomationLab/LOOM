// expected volume: 15443.0 mm3
// Volume = plate 60*40*6 - pi*4^2*6 (hole) + pin pi*4^2*20 (shank) + pi*6^2*3 (head) = 14400 - 301.6 + 1005.3 + 339.3 = 15443.0 mm3.
// expected box: -30 -20 -14 30 20 9 mm
MT PinInPlate {
  descriptor { role Assembly; usage Template; }
  naturalLanguage { summary "Skill example (assembly-mating): a headed pin in a plate's hole. The plate is the base; each part gives a named frame (JointOrigin): the plate the top of its hole, the pin the underside of its head; one OriginJoint puts frame on frame, so the pin follows the hole when the plate changes."; }
  methodSignature {
    values configuration;
    output Solid plate source algorithm.plate.solid;
    output Solid pin source algorithm.pinInHole.solid;
  }
  configuration {
    parameter Length thickness domain [2 mm,20 mm] default 6 mm;
    parameter Length holeX domain [-25 mm,25 mm] default 15 mm;
    parameter Length pinDiameter domain [2 mm,12 mm] default 8 mm;
  }
  algorithm {
    // the base part: a plate with a hole, drawn where it stays, named and grounded (component Plate); the pin is mated onto it
    module Geometry.Planes.StandardPlane top;
    top.orientation = "XY";
    module Geometry.Sketches.Sketch plateOutline;
    plateOutline.plane = top.plane;
    plateOutline.entities = ["rectangle edge centre O 60mm 40mm", "point h 15mm 0mm", "circle hole h 4mm",
      "dim dx O h #0", "dim dy O h 0mm", "dim diameter hole #1"];
    plateOutline.dimensions = [inputs.holeX, inputs.pinDiameter];
    module Geometry.Solids.ExtrudeClosedProfile plateBody;
    plateBody.profile = plateOutline.profile; plateBody.plane = plateOutline.plane; plateBody.distance = inputs.thickness;
    // the plate's frame for the pin: the top of the hole, axis up, from the same numbers that place the hole
    module Geometry.Points.PointXYZ holeTop;
    holeTop.x = inputs.holeX; holeTop.y = 0 mm; holeTop.z = inputs.thickness;
    module Geometry.Assembly.Component platePart;
    platePart.solids = [plateBody.solid]; platePart.name = "Plate"; platePart.grounded = true;
    module Geometry.Joints.JointOrigin plate;
    plate.solid = platePart.parts[0]; plate.at = holeTop.point; plate.name = "hole";

    // the pin (component Pin), drawn at its own origin: the underside of its head at z = 0, the shank down -Z
    module Geometry.Planes.StandardPlane side;
    side.orientation = "XZ";
    module Geometry.Sketches.Sketch pinSection;
    pinSection.plane = side.plane;
    pinSection.entities = ["point a 0 -0.02", "point b 0.004 -0.02", "point c 0.004 0", "point d 0.006 0", "point e 0.006 0.003", "point f 0 0.003",
      "line l1 a b", "line l2 b c", "line l3 c d", "line l4 d e", "line l5 e f", "line l6 f a", "axis spin a f",
      "dim dx a b #0"];
    pinSection.dimensions = [inputs.pinDiameter / 2];
    module Geometry.Solids.RevolveProfile pinBody;
    pinBody.profile = pinSection.profile; pinBody.axis = pinSection.axis;
    module Geometry.Points.PointXYZ headUnderside;
    headUnderside.x = 0 mm; headUnderside.y = 0 mm; headUnderside.z = 0 mm;
    module Geometry.Assembly.Component pinPart;
    pinPart.solids = [pinBody.solid]; pinPart.name = "Pin";
    module Geometry.Joints.JointOrigin pin;
    pin.solid = pinPart.parts[0]; pin.at = headUnderside.point; pin.name = "seat";

    // the mate: the pin's seat onto the plate's hole frame (rigid: a press-fit pin)
    module Geometry.Joints.OriginJoint pinInHole;
    pinInHole.solid = pin.solid; pinInHole.origin = "seat"; pinInHole.parent = plate.solid; pinInHole.parentOrigin = "hole";
  }
}

// expected volume: 15443.0 mm3
// Volume = plate 60*40*6 - pi*4^2*6 (hole) + pin pi*4^2*20 (shank) + pi*6^2*3 (head) = 14400 - 301.6 + 1005.3 + 339.3 = 15443.0 mm3.
// expected box: -30 -20 -14 30 20 9 mm
MT PinInPlate {
  descriptor { role Assembly; usage Template; }
  about { summary "Skill example (assembly-mating): a headed pin in a plate's hole. The plate is the base; two mate lines hold the pin: its shank in the hole, the underside of its head on the plate's top. The faces are named, so the pin follows the hole and the thickness when the plate changes."; }
  outputs {
    output List<Solid> plate source steps.platePart.parts;
    output List<Solid> pin source steps.pinPart.parts;
  }
  parameters {
    parameter Length thickness domain [2 mm,20 mm] default 6 mm;
    parameter Length holeX domain [-25 mm,25 mm] default 15 mm;
    parameter Length pinDiameter domain [2 mm,12 mm] default 8 mm;
  }
  steps {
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
    module Geometry.Operations.AssignMaterial plateMetal;   // what each part is made of: its mass and its look, so the two never look alike
    plateMetal.solid = plateBody.solid; plateMetal.material = "Aluminium 6061";
    module Geometry.Assembly.Component platePart;
    platePart.solids = [plateMetal.solid]; platePart.name = "Plate"; platePart.grounded = true;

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
    module Geometry.Operations.AssignMaterial pinMetal;
    pinMetal.solid = pinBody.solid; pinMetal.material = "Brass C360";
    module Geometry.Assembly.Component pinPart;
    pinPart.solids = [pinMetal.solid]; pinPart.name = "Pin";

    // the mates: after them pinPart is where they put it, in the outputs too. Two faces of the pin are round (shank and head) and two look down
    // (the tip and the underside of the head): near says which, in the pin's own coordinates
    mate pinPart.round near (0 mm, 0 mm, -10 mm) in platePart.wall;
    mate pinPart.bottom near (0 mm, 0 mm, 0 mm) on platePart.top;
  }
}

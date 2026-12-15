// expected volume: 62137.2 mm3
// Volume = plate 100*60*8 + knob pi*15^2*20 = 48000 + 14137.2 = 62137.2 mm3.
// expected box: -50 -30 0 50 30 28 mm
MT KnobOnPlate {
  descriptor { role Assembly; usage Template; }
  about { summary "Skill example (colours-and-materials): a knob on a plate. The plate is bare aluminium and keeps its material's colour; the knob is moulded plastic in the accent colour, a parameter. The colour goes on the body before it becomes a component, so the mass stays the material's and every copy has it."; }
  outputs {
    output Solid plate source steps.plate.solid;
    output Solid knob source steps.knobOnPlate.solid;
  }
  parameters {
    parameter Length thickness domain [3 mm,20 mm] default 8 mm;
    parameter Length knobHeight domain [10 mm,40 mm] default 20 mm;
    parameter String accent default "#c8452f";
  }
  steps {
    module Geometry.Planes.StandardPlane ground;
    ground.orientation = "XY";

    // the plate: bare aluminium, so its material's colour is the right one
    module Geometry.Sketches.Sketch plateOutline;
    plateOutline.plane = ground.plane;
    plateOutline.entities = ["rectangle edge centre O 100mm 60mm"];
    module Geometry.Solids.ExtrudeClosedProfile plateBody;
    plateBody.profile = plateOutline.profile; plateBody.plane = plateOutline.plane; plateBody.distance = inputs.thickness;
    module Geometry.Operations.AssignMaterial plateMetal;
    plateMetal.solid = plateBody.solid; plateMetal.material = "Aluminium 6061";
    module Geometry.Points.PointXYZ plateTop;
    plateTop.x = 0 mm; plateTop.y = 0 mm; plateTop.z = inputs.thickness;
    module Geometry.Assembly.Component platePart;
    platePart.solids = [plateMetal.solid]; platePart.name = "Plate"; platePart.grounded = true;
    module Geometry.Joints.JointOrigin plate;
    plate.solid = platePart.parts[0]; plate.at = plateTop.point; plate.name = "knobSeat";

    // the knob: what a hand takes hold of, so it has the accent colour; plastic gives its mass, the paint only its look
    module Geometry.Sketches.Sketch knobOutline;
    knobOutline.plane = ground.plane;
    knobOutline.entities = ["circle edge O 15mm"];
    module Geometry.Solids.ExtrudeClosedProfile knobBody;
    knobBody.profile = knobOutline.profile; knobBody.plane = knobOutline.plane; knobBody.distance = inputs.knobHeight;
    module Geometry.Operations.AssignMaterial knobPlastic;
    knobPlastic.solid = knobBody.solid; knobPlastic.material = "ABS Plastic";
    module Geometry.Operations.BodyAppearance knobColour;
    knobColour.solid = knobPlastic.solid; knobColour.colour = inputs.accent; knobColour.finish = "satin";
    module Geometry.Points.PointXYZ knobFoot;
    knobFoot.x = 0 mm; knobFoot.y = 0 mm; knobFoot.z = 0 mm;
    module Geometry.Assembly.Component knobPart;
    knobPart.solids = [knobColour.solid]; knobPart.name = "Knob";
    module Geometry.Joints.JointOrigin knob;
    knob.solid = knobPart.parts[0]; knob.at = knobFoot.point; knob.name = "foot";

    module Geometry.Joints.OriginJoint knobOnPlate;
    knobOnPlate.solid = knob.solid; knobOnPlate.origin = "foot"; knobOnPlate.parent = plate.solid; knobOnPlate.parentOrigin = "knobSeat";
  }
}

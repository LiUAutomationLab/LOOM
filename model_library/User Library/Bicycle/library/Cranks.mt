MT Cranks {
  descriptor { generatedBy "tools/models/gen_bicycle.py"; role Part; version "0.1"; usage Template; }
  about { summary "Tapered crank arms (the right arm is its own output), pedal spindles and crank bolts, drawn at crank angle 0 with the bottom-bracket axle on the origin (y across); the root turns them by crankAngle."; }
  outputs {
    output Solid rightArm source steps.rightArm.solid;
    output List<Solid> parts source steps.parts;
  }
  parameters {
    parameter Length crankLen domain [0.14 m,0.2 m] default 0.1725 m;
  }
  steps {
    let List<Solid> parts = [];
    module Bicycle.library.Taper crankR1;
    crankR1.x1 = 0 m;
    crankR1.y1 = 0.066 m;
    crankR1.z1 = 0 m;
    crankR1.x2 = inputs.crankLen;
    crankR1.y2 = 0.075 m;
    crankR1.z2 = 0 m;
    crankR1.radius1 = 0.016 m;
    crankR1.radius2 = 0.0095 m;
    crankR1.material = "Aluminium 7075";
    module Geometry.Operations.BodyAppearance rightArm; rightArm.solid = crankR1.solid; rightArm.colour = "#2b2c2f";
    module Bicycle.library.Taper crankL2;
    crankL2.x1 = 0 m;
    crankL2.y1 = -0.066 m;
    crankL2.z1 = 0 m;
    crankL2.x2 = (0 m - inputs.crankLen);
    crankL2.y2 = -0.075 m;
    crankL2.z2 = 0 m;
    crankL2.radius1 = 0.016 m;
    crankL2.radius2 = 0.0095 m;
    crankL2.material = "Aluminium 7075";
    module Geometry.Operations.BodyAppearance crankL2Paint;
    crankL2Paint.solid = crankL2.solid;
    crankL2Paint.colour = "#2b2c2f";
    append crankL2Paint.solid to parts;
    module Bicycle.library.Strut pedalAxleR3;
    pedalAxleR3.x1 = inputs.crankLen;
    pedalAxleR3.y1 = 0.075 m;
    pedalAxleR3.z1 = 0 m;
    pedalAxleR3.x2 = inputs.crankLen;
    pedalAxleR3.y2 = 0.135 m;
    pedalAxleR3.z2 = 0 m;
    pedalAxleR3.radius = 0.0045 m;
    pedalAxleR3.material = "Steel";
    append pedalAxleR3.solid to parts;
    module Bicycle.library.Strut pedalAxleL4;
    pedalAxleL4.x1 = (0 m - inputs.crankLen);
    pedalAxleL4.y1 = -0.075 m;
    pedalAxleL4.z1 = 0 m;
    pedalAxleL4.x2 = (0 m - inputs.crankLen);
    pedalAxleL4.y2 = -0.135 m;
    pedalAxleL4.z2 = 0 m;
    pedalAxleL4.radius = 0.0045 m;
    pedalAxleL4.material = "Steel";
    append pedalAxleL4.solid to parts;
    module Geometry.Points.PointXYZ crankBoltR5A;
    crankBoltR5A.x = 0 m;
    crankBoltR5A.y = 0.072 m;
    crankBoltR5A.z = 0 m;
    module Geometry.Points.PointXYZ crankBoltR5B;
    crankBoltR5B.x = 0 m;
    crankBoltR5B.y = 0.05 m;
    crankBoltR5B.z = 0 m;
    module Geometry.Curves.TwoPointLine crankBoltR5Axis;
    crankBoltR5Axis.startPoint = crankBoltR5A.point;
    crankBoltR5Axis.endPoint = crankBoltR5B.point;
    module Geometry.Hardware.FastenerPart crankBoltR5;
    crankBoltR5.part = "screw";
    crankBoltR5.size = "M8";
    crankBoltR5.length = 0.016 m;
    crankBoltR5.axis = crankBoltR5Axis.line;
    crankBoltR5.material = "Steel";
    append crankBoltR5.solid to parts;
    module Geometry.Points.PointXYZ crankBoltL6A;
    crankBoltL6A.x = 0 m;
    crankBoltL6A.y = -0.072 m;
    crankBoltL6A.z = 0 m;
    module Geometry.Points.PointXYZ crankBoltL6B;
    crankBoltL6B.x = 0 m;
    crankBoltL6B.y = -0.05 m;
    crankBoltL6B.z = 0 m;
    module Geometry.Curves.TwoPointLine crankBoltL6Axis;
    crankBoltL6Axis.startPoint = crankBoltL6A.point;
    crankBoltL6Axis.endPoint = crankBoltL6B.point;
    module Geometry.Hardware.FastenerPart crankBoltL6;
    crankBoltL6.part = "screw";
    crankBoltL6.size = "M8";
    crankBoltL6.length = 0.016 m;
    crankBoltL6.axis = crankBoltL6Axis.line;
    crankBoltL6.material = "Steel";
    append crankBoltL6.solid to parts;
  }
}

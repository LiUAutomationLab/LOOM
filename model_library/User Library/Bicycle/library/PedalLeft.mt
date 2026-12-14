MT PedalLeft {
  descriptor { generatedBy "tools/models/gen_bicycle.py"; version "0.1"; usage Template; }
  naturalLanguage { summary "Left platform pedal (filleted box) at crank angle 0; the root turns it about its spindle to keep it level."; }
  methodSignature {
    values configuration;
    output List<Solid> parts source algorithm.parts;
  }
  configuration {
    parameter Length wheelbase domain [0.8 m,1.3 m] default 1.00 m;
    parameter Length wheelR domain [0.2 m,0.45 m] default 0.34 m;
    parameter Length bbX domain [0.3 m,0.6 m] default 0.41 m;
    parameter Length bbDrop domain [0 m,0.15 m] default 0.07 m;
    parameter Length seatLen domain [0.35 m,0.75 m] default 0.56 m;
    parameter Angle seatAngle domain [60 deg,85 deg] default 73.5 deg;
    parameter Length headTopX domain [0.6 m,1.1 m] default 0.795 m;
    parameter Length headTopZ domain [0.6 m,1.0 m] default 0.855 m;
    parameter Angle headAngle domain [60 deg,85 deg] default 73 deg;
    parameter Length headLen domain [0.08 m,0.3 m] default 0.17 m;
    parameter Length crankLen domain [0.14 m,0.2 m] default 0.1725 m;
    parameter Angle crankAngle domain [-90 deg,90 deg] default -25 deg;
  }
  algorithm {
    let List<Solid> parts = [];
    let Length az = inputs.wheelR;
    let Length fx = inputs.wheelbase;
    let Length bbx = inputs.bbX;
    let Length bbz = inputs.wheelR - inputs.bbDrop;
    let Length stx = inputs.bbX - inputs.seatLen * cos(inputs.seatAngle);
    let Length stz = inputs.wheelR - inputs.bbDrop + inputs.seatLen * sin(inputs.seatAngle);
    let Length htx = inputs.headTopX;
    let Length htz = inputs.headTopZ;
    let Length hbx = inputs.headTopX + inputs.headLen * cos(inputs.headAngle);
    let Length hbz = inputs.headTopZ - inputs.headLen * sin(inputs.headAngle);
    let Angle crankA = 0 deg;
    let Length rr = 0.1011 m;
    let Length rc = 0.0384 m;
    let Length cy = 0.0473 m;
    let Length cogX = 0 m;
    let Length rj = 0.0202 m;
    let Length j1x = 0 m - 0.004 m;
    let Length j1z = az - 0.07 m;
    let Length j2x = 0 m - 0.0123 m;
    let Length j2z = az - 0.12 m;
    module Geometry.Points.PointXYZ pedalCornerL;
    pedalCornerL.x = ((bbx + inputs.crankLen * cos(crankA + 180 deg)) - 0.05 m - bbx);
    pedalCornerL.y = -0.133 m;
    pedalCornerL.z = ((bbz + inputs.crankLen * sin(crankA + 180 deg)) - 0.01 m - bbz);
    module Geometry.Solids.Box pedalBoxL;
    pedalBoxL.corner = pedalCornerL.point;
    pedalBoxL.sizeX = 0.1 m;
    pedalBoxL.sizeY = 0.048 m;
    pedalBoxL.sizeZ = 0.02 m;
    module Geometry.Operations.AssignMaterial pedalMatL;
    pedalMatL.solid = pedalBoxL.solid;
    pedalMatL.material = "Aluminium 6061";
    module Geometry.Operations.FilletEdges pedalRoundL;
    pedalRoundL.solid = pedalMatL.solid;
    pedalRoundL.radius = 0.005 m;
    pedalRoundL.selector = "all";
    module Geometry.Points.PointXYZ pedalOpenL;
    pedalOpenL.x = ((bbx + inputs.crankLen * cos(crankA + 180 deg)) - bbx);
    pedalOpenL.y = -0.10900000000000001 m;
    pedalOpenL.z = ((bbz + inputs.crankLen * sin(crankA + 180 deg)) - 0.01 m - bbz);
    module Geometry.Operations.ShellSolid pedalL;
    pedalL.solid = pedalRoundL.solid;
    pedalL.thickness = 0.0025 m;
    pedalL.at = [pedalOpenL.point];
    module Geometry.Operations.BodyAppearance pedalLPaint;
    pedalLPaint.solid = pedalL.solid;
    pedalLPaint.colour = "#1b1c1e";
    append pedalLPaint.solid to parts;
  }
}

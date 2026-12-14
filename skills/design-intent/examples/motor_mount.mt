// expected volume: 19101.3 mm3
// INTENT
//   Function:   holds a NEMA 17 stepper motor on its face; the motor's pilot boss sits in the centre bore.
//   Interfaces: 22 mm pilot boss (centre bore), four M3 screws on a 31 mm square (M3 clearance holes, 3.4 mm).
//   Process:    machined from 6 mm aluminium plate (assumed: the task did not say; plate is the usual choice).
//   Datums:     origin at the bore centre on the underside; symmetric about XZ and YZ.
//   Parameters: size, thickness, boreDiameter, screwSpacing.
//   Plan:       1 plate outline with the bore (one sketch) -> 2 extrude -> 3 screw centres as sketch points -> 4 one M3 hole series at them.
// Volume = 60*60*6 - pi*11^2*6 - 4*pi*1.7^2*6 = 21600 - 2280.8 - 217.9 = 19101.3 mm3.
MT MotorMount {
  descriptor { usage Template; }
  naturalLanguage { summary "Skill example (design-intent): a NEMA 17 motor mount plate. Function, interfaces, process, datums and parameters are written first; the tree follows the plan: one sketch, extrude, the screw centres as sketch points and one hole series at them."; }
  methodSignature {
    values configuration;
    output Solid solid source algorithm.motorMount.solid;
  }
  configuration {
    parameter Length size domain [0.03 m,0.5 m] default 60 mm;
    parameter Length thickness domain [0.002 m,0.05 m] default 6 mm;
    parameter Length boreDiameter domain [0.005 m,0.2 m] default 22 mm;
    parameter Length screwSpacing domain [0.01 m,0.4 m] default 31 mm;
  }
  algorithm {
    // 1-2 plate with the pilot bore: one sketch, extruded
    module Geometry.Planes.StandardPlane top;
    top.orientation = "XY";
    module Geometry.Sketches.Sketch plateOutline;
    plateOutline.plane = top.plane;
    plateOutline.entities = ["rectangle edge centre O #0 #0", "circle bore O 11mm", "dim diameter bore #1"];
    plateOutline.dimensions = [inputs.size, inputs.boreDiameter];
    module Geometry.Solids.ExtrudeClosedProfile plate;
    plate.profile = plateOutline.profile;
    plate.plane = plateOutline.plane;
    plate.distance = inputs.thickness;

    // 3-5 the four screw centres sketched on the top face, one M3 clearance hole series at those points
    module Geometry.Planes.OffsetPlane topFace;
    topFace.plane = top.plane; topFace.distance = inputs.thickness;
    module Geometry.Sketches.Sketch screwCentres;
    screwCentres.plane = topFace.plane;
    screwCentres.entities = [
      "point s1 15mm 15mm", "point s2 -15mm 15mm", "point s3 -15mm -15mm", "point s4 15mm -15mm",
      "dim dx O s1 #0", "dim dy O s1 #0", "dim dx s2 O #0", "dim dy O s2 #0",
      "dim dx s3 O #0", "dim dy s3 O #0", "dim dx O s4 #0", "dim dy s4 O #0"
    ];
    screwCentres.dimensions = [inputs.screwSpacing / 2];
    module Geometry.Sketches.SketchPoints screwPoints;
    screwPoints.plane = screwCentres.plane;
    module Geometry.Hardware.IsoHoleSeries motorMount;
    motorMount.solid = plate.solid; motorMount.at = screwPoints.points; motorMount.size = "M3"; motorMount.kind = "simple";
  }
}

// expected volume: 39434.5 mm3
// BEFORE the edit (model-editing's worked example; plate_after.mt is the same model after the task). An 80 x 50 x 10 mm mounting
// plate with two 6 mm holes 50 mm apart: one hole, mirrored across the YZ plane. Volume = 80*50*10 - 2*pi*3^2*10 = 39434.5 mm3.
// The task: "Make the plate 2 mm thinner, put the holes 60 mm apart and round its corners to 5 mm."
MT EditPlate {
  descriptor { usage Template; }
  naturalLanguage { summary "Skill example (model-editing), before: a mounting plate, one hole mirrored, driven by parameters."; }
  methodSignature {
    values configuration;
    output Solid solid source algorithm.holes.solid;
  }
  configuration {
    parameter Length length domain [0.02 m,1 m] default 80 mm;
    parameter Length width domain [0.02 m,1 m] default 50 mm;
    parameter Length thickness domain [0.002 m,0.1 m] default 10 mm;
    parameter Length holeSpacing domain [0.01 m,1 m] default 50 mm;
    parameter Length holeDiameter domain [0.002 m,0.05 m] default 6 mm;
  }
  algorithm {
    // Base feature: the plate outline, centred on the origin, extruded up
    module Geometry.Planes.StandardPlane top;
    top.orientation = "XY";
    module Geometry.Sketches.Sketch plateOutline;
    plateOutline.plane = top.plane;
    plateOutline.entities = ["rectangle edge centre O #0 #1"];
    plateOutline.dimensions = [inputs.length, inputs.width];
    module Geometry.Solids.ExtrudeClosedProfile plate;
    plate.profile = plateOutline.profile;
    plate.plane = plateOutline.plane;
    plate.distance = inputs.thickness;

    // Holes: one through hole on the top face, mirrored across YZ
    module Geometry.Points.PointXYZ holeAt;
    holeAt.x = inputs.holeSpacing / 2; holeAt.y = 0 m; holeAt.z = inputs.thickness;
    module Geometry.Operations.HoleAtPoints hole;
    hole.solid = plate.solid; hole.at = [holeAt.point]; hole.diameter = inputs.holeDiameter; hole.depth = 0 m;
    module Geometry.Planes.StandardPlane sideways;
    sideways.orientation = "YZ";
    module Geometry.Operations.MirrorFeature holes;
    holes.feature = hole.solid; holes.plane = sideways.plane;
  }
}

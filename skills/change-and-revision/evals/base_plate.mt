MT BasePlate {
  descriptor { usage Template; }
  about { summary "A base plate 120 x 60 x 10 mm with two 9 mm bolt holes 80 mm apart. The assembly mates on its holes and its drawing dimensions plate and holes."; }
  outputs {
    output Solid solid source steps.holes.solid;
  }
  parameters {
    parameter Length length domain [0.02 m,1 m] default 120 mm;
    parameter Length width domain [0.02 m,1 m] default 60 mm;
    parameter Length thickness domain [0.002 m,0.1 m] default 10 mm;
    parameter Length holeSpacing domain [0.01 m,1 m] default 80 mm;
    parameter Length holeDiameter domain [0.002 m,0.05 m] default 9 mm;
  }
  steps {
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

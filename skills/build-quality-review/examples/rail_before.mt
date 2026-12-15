// expected volume: 21147.6 mm3
// BEFORE the review (build-quality-review's worked example). A 90 x 30 x 8 mm rail with a 6 mm hole 15 mm from each end.
// Volume = 90*30*8 - 2*pi*3^2*8 = 21147.6 mm3, the same before and after.
// The holes stand at typed 15 and 75 mm, so a shorter rail runs under them; plane2 is used by nothing; the steps have numbers for names.
MT RailBefore {
  descriptor { usage Template; }
  about { summary "Skill example (build-quality-review), before: a rail with two holes."; }
  outputs {
    output Solid solid source steps.hole1.solid;
  }
  parameters {
    parameter Length length domain [0.04 m,1 m] default 90 mm;
    parameter Length width domain [0.01 m,0.2 m] default 30 mm;
    parameter Length thickness domain [0.002 m,0.05 m] default 8 mm;
  }
  steps {
    module Geometry.Planes.StandardPlane plane1;
    plane1.orientation = "XY";
    module Geometry.Planes.StandardPlane plane2;
    plane2.orientation = "YZ";
    module Geometry.Sketches.Sketch sketch1;
    sketch1.plane = plane1.plane;
    sketch1.entities = ["rectangle edge O #0 #1"];
    sketch1.dimensions = [inputs.length, inputs.width];
    module Geometry.Solids.ExtrudeClosedProfile extrude1;
    extrude1.profile = sketch1.profile;
    extrude1.plane = sketch1.plane;
    extrude1.distance = inputs.thickness;
    module Geometry.Points.PointXYZ point1;
    point1.x = 15 mm; point1.y = 15 mm; point1.z = inputs.thickness;
    module Geometry.Points.PointXYZ point2;
    point2.x = 75 mm; point2.y = 15 mm; point2.z = inputs.thickness;
    module Geometry.Operations.HoleAtPoints hole1;
    hole1.solid = extrude1.solid; hole1.at = [point1.point, point2.point]; hole1.diameter = 6 mm; hole1.depth = 0 m;
  }
}

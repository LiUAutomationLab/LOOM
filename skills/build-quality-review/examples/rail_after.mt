// expected volume: 21147.6 mm3
// AFTER the review (build-quality-review's worked example). A 90 x 30 x 8 mm rail with a 6 mm hole 15 mm from each end.
// Volume = 90*30*8 - 2*pi*3^2*8 = 21147.6 mm3, the same before and after.
// Each hole is placed from the length, so it stays 15 mm from its end; the plane nothing used is gone; the steps say what they are.
MT RailAfter {
  descriptor { usage Template; }
  about { summary "Skill example (build-quality-review), after: a rail with two holes."; }
  outputs {
    output Solid solid source steps.holes.solid;
  }
  parameters {
    parameter Length length domain [0.04 m,1 m] default 90 mm;
    parameter Length width domain [0.01 m,0.2 m] default 30 mm;
    parameter Length thickness domain [0.002 m,0.05 m] default 8 mm;
    parameter Length holeFromEnd domain [0.005 m,0.1 m] default 15 mm;
  }
  steps {
    module Geometry.Planes.StandardPlane datum;
    datum.orientation = "XY";
    module Geometry.Sketches.Sketch outline;
    outline.plane = datum.plane;
    outline.entities = ["rectangle edge O #0 #1"];
    outline.dimensions = [inputs.length, inputs.width];
    module Geometry.Solids.ExtrudeClosedProfile rail;
    rail.profile = outline.profile;
    rail.plane = outline.plane;
    rail.distance = inputs.thickness;
    module Geometry.Points.PointXYZ nearEnd;
    nearEnd.x = inputs.holeFromEnd; nearEnd.y = inputs.width / 2; nearEnd.z = inputs.thickness;
    module Geometry.Points.PointXYZ farEnd;
    farEnd.x = inputs.length - inputs.holeFromEnd; farEnd.y = inputs.width / 2; farEnd.z = inputs.thickness;
    module Geometry.Operations.HoleAtPoints holes;
    holes.solid = rail.solid; holes.at = [nearEnd.point, farEnd.point]; holes.diameter = 6 mm; holes.depth = 0 m;
  }
}

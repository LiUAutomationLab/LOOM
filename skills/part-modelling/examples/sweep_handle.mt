// expected volume: 18901.4 mm3
// A U-shaped grab handle: a 12 mm round section swept along one path. The path is a RoundedPolyline through four points (up a 60 mm
// leg, across 60 mm, down the other leg) with its two corners rounded R15; the section is a circle in its own sketch, and the Sweep
// moves it to the start of the path and keeps it square to the path. Not cylinders and torus pieces: one section, one path, one feature.
// Path length = 2*(60 - 15) + (60 - 2*15) + 2*(pi/2*15) = 90 + 30 + 47.124 = 167.124 mm.
// Volume = section area x path length (the section stays small against the bend): pi*6^2 * 167.124 = 18901.4 mm3.
MT HandleSweep {
  descriptor { usage Template; }
  naturalLanguage { summary "Skill example (part-modelling): a U grab handle, a round section swept along one rounded path."; }
  methodSignature {
    values configuration;
    output Solid solid source algorithm.handle.solid;
  }
  configuration {
    parameter Length span domain [0.02 m,0.5 m] default 60 mm;
    parameter Length height domain [0.02 m,0.5 m] default 60 mm;
    parameter Length bendRadius domain [0.005 m,0.2 m] default 15 mm;
    parameter Length barDiameter domain [0.003 m,0.05 m] default 12 mm;
  }
  algorithm {
    // The path: up a leg, across the top, down the other leg, its corners rounded (front plane: x across, z up)
    module Geometry.Points.PointXYZ leftFoot;
    leftFoot.x = -inputs.span / 2; leftFoot.y = 0 m; leftFoot.z = 0 m;
    module Geometry.Points.PointXYZ leftTop;
    leftTop.x = -inputs.span / 2; leftTop.y = 0 m; leftTop.z = inputs.height;
    module Geometry.Points.PointXYZ rightTop;
    rightTop.x = inputs.span / 2; rightTop.y = 0 m; rightTop.z = inputs.height;
    module Geometry.Points.PointXYZ rightFoot;
    rightFoot.x = inputs.span / 2; rightFoot.y = 0 m; rightFoot.z = 0 m;
    module Geometry.Curves.RoundedPolyline handlePath;
    handlePath.points = [leftFoot.point, leftTop.point, rightTop.point, rightFoot.point];
    handlePath.radius = inputs.bendRadius;

    // The section: a circle in a sketch of its own (where it is drawn does not matter: the sweep puts it on the path's start)
    module Geometry.Planes.StandardPlane top;
    top.orientation = "XY";
    module Geometry.Sketches.Sketch section;
    section.plane = top.plane;
    section.entities = ["circle bar O 6mm", "dim diameter bar #0"];
    section.dimensions = [inputs.barDiameter];

    module Geometry.Solids.Sweep handle;
    handle.profile = section.profile;
    handle.path = handlePath.curve;
  }
}

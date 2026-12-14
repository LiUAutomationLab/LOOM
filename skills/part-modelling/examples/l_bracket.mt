// expected volume: 71214.6 mm3
// Design intent: an angle bracket that bolts down through one 10 mm hole and carries a load on its upright wall. Process: machined
// (or bent) from 10 mm stock, so the whole side view is ONE outline: an L, sketched on the side plane and extruded the full length once.
// Not a base box plus a wall box plus a union: an engineer sees an L section, not two blocks.
// Base 80 x 40 x 10 mm, wall 10 mm thick and 60 mm high along the back edge, a 10 mm hole through the base in the middle of the
// length, 20 mm from the front edge. Volume = 80*40*10 + 80*10*50 - pi*5^2*10 = 71214.6 mm3.
// Tree: L outline -> extrude -> hole. Driving parameters in configuration; the sketch's dimensions read them.
MT LBracket {
  descriptor { usage Template; }
  naturalLanguage { summary "Skill example (part-modelling): an L bracket from one L-shaped side profile extruded once, and one hole feature, driven by parameters."; }
  methodSignature {
    values configuration;
    output Solid solid source algorithm.bracket.solid;
  }
  configuration {
    parameter Length length domain [0.01 m,1 m] default 80 mm;
    parameter Length depth domain [0.01 m,1 m] default 40 mm;
    parameter Length height domain [0.01 m,1 m] default 60 mm;
    parameter Length thickness domain [0.001 m,0.1 m] default 10 mm;
    parameter Length holeDiameter domain [0.001 m,0.1 m] default 10 mm;
    parameter Length holeFromFront domain [0.001 m,1 m] default 20 mm;
  }
  algorithm {
    // Base feature: the L section, on the side plane (u = y, v = z), extruded along +x
    module Geometry.Planes.StandardPlane side;
    side.orientation = "YZ";
    module Geometry.Sketches.Sketch section;
    section.plane = side.plane;
    section.entities = [
      "point a 0 0", "point b 0.04 0", "point c 0.04 0.06", "point d 0.03 0.06", "point e 0.03 0.01", "point f 0 0.01",
      "line bottom a b", "line back b c", "line wallTop c d", "line wallFront d e", "line baseTop e f", "line front f a",
      "coincident O a",
      "horizontal bottom", "horizontal wallTop", "horizontal baseTop", "vertical back", "vertical wallFront", "vertical front",
      "dim dx a b #0", "dim dy b c #1", "dim dx d c #2", "dim dy a f #2"
    ];
    section.dimensions = [inputs.depth, inputs.height, inputs.thickness];
    module Geometry.Solids.ExtrudeClosedProfile bar;
    bar.profile = section.profile;
    bar.plane = section.plane;
    bar.distance = inputs.length;

    // The bolt hole: a hole feature on the base's top face, through
    module Geometry.Points.PointXYZ holeAt;
    holeAt.x = inputs.length / 2; holeAt.y = inputs.holeFromFront; holeAt.z = inputs.thickness;
    module Geometry.Operations.HoleAtPoints bracket;
    bracket.solid = bar.solid; bracket.at = [holeAt.point]; bracket.diameter = inputs.holeDiameter; bracket.depth = 0 m;
  }
}

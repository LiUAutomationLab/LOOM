MT PP1_04 {
  descriptor { usage Template; }
  naturalLanguage { summary "Practice problem 1.4 (basic sketch and extrusion, inch): an elliptical flange 1.6 x 0.5 x 0.15 in with two 0.125 in holes 0.175 in from its ends, on a 0.45 in round boss 0.45 in long with a 0.25 in (across flats) hexagon socket 0.3 in deep. Expected volume 0.146 in3 (2392 mm3)."; }
  methodSignature {
    output Solid solid source algorithm.socket.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Planes.StandardPlane plane_xy;
    plane_xy.orientation = "XY";

    // Boss: 0.45 in diameter, 0.45 in up from the origin (the origin is the centre of the boss's free end).
    module Geometry.Sketches.Sketch boss_sketch;
    boss_sketch.plane = plane_xy.plane;
    boss_sketch.entities = ["point b0 0mm 0mm", "coincident O b0", "circle boss_edge b0 5.715mm", "dim radius boss_edge #0"];
    boss_sketch.dimensions = [0.225 in];
    module Geometry.Solids.ExtrudeClosedProfile boss;
    boss.profile = boss_sketch.profile;
    boss.plane = boss_sketch.plane;
    boss.distance = 0.45 in;

    // Flange: MT sketches have no ellipse, so a 1.6 in circle is extruded 0.15 in and squashed to 0.5 in across (Y x 0.3125).
    module Geometry.Planes.OffsetPlane flange_plane;
    flange_plane.plane = plane_xy.plane;
    flange_plane.distance = 0.45 in;
    module Geometry.Sketches.Sketch flange_sketch;
    flange_sketch.plane = flange_plane.plane;
    flange_sketch.entities = ["point f0 0mm 0mm", "coincident O f0", "circle rim f0 20.32mm", "dim radius rim #0"];
    flange_sketch.dimensions = [0.8 in];
    module Geometry.Solids.ExtrudeClosedProfile flange_disc;
    flange_disc.profile = flange_sketch.profile;
    flange_disc.plane = flange_sketch.plane;
    flange_disc.distance = 0.15 in;
    module Geometry.Points.PointXYZ axis_point;
    module Geometry.Operations.ScaleSolid flange;
    flange.solid = flange_disc.solid;
    flange.factorY = 0.3125;
    flange.about = [axis_point.point];
    module Geometry.Boolean.BooleanUnion body;
    body.target = boss.solid;
    body.tool = flange.solid;

    // Two 0.125 in holes, 0.175 in in from the ends (one sketch may hold only one outer loop, so one cut each).
    module Geometry.Sketches.Sketch hole1_sketch;
    hole1_sketch.plane = flange_plane.plane;
    hole1_sketch.entities = ["point h1 15.875mm 0mm", "circle hole1 h1 1.5875mm", "horizontal O h1", "dim dx O h1 #0", "dim radius hole1 #1"];
    hole1_sketch.dimensions = [0.625 in, 0.0625 in];
    module Geometry.Operations.ExtrudeCutThroughAll hole1_cut;
    hole1_cut.solid = body.solid;
    hole1_cut.profile = hole1_sketch.profile;
    hole1_cut.plane = hole1_sketch.plane;
    module Geometry.Sketches.Sketch hole2_sketch;
    hole2_sketch.plane = flange_plane.plane;
    hole2_sketch.entities = ["point h2 -15.875mm 0mm", "circle hole2 h2 1.5875mm", "horizontal O h2", "dim dx h2 O #0", "dim radius hole2 #1"];
    hole2_sketch.dimensions = [0.625 in, 0.0625 in];
    module Geometry.Operations.ExtrudeCutThroughAll hole2_cut;
    hole2_cut.solid = hole1_cut.solid;
    hole2_cut.profile = hole2_sketch.profile;
    hole2_cut.plane = hole2_sketch.plane;

    // Hexagon socket, 0.25 in across flats (flats parallel to the long axis), 0.3 in deep from the boss end.
    module Geometry.Sketches.Sketch hex_sketch;
    hex_sketch.plane = plane_xy.plane;
    hex_sketch.entities = [
      "point x1 3.6662mm 0mm",
      "point x2 1.8331mm 3.175mm",
      "point x3 -1.8331mm 3.175mm",
      "point x4 -3.6662mm 0mm",
      "point x5 -1.8331mm -3.175mm",
      "point x6 1.8331mm -3.175mm",
      "line e1 x1 x2",
      "line e2 x2 x3",
      "line e3 x3 x4",
      "line e4 x4 x5",
      "line e5 x5 x6",
      "line e6 x6 x1",
      "point y0 0mm 3.175mm",
      "axis a1 x1 x4",
      "axis a2 O y0",
      "midpoint O a1",
      "horizontal a1",
      "vertical a2",
      "online y0 e2",
      "symmetric x2 x6 a1",
      "symmetric x3 x5 a1",
      "symmetric x2 x3 a2",
      "equal e1 e2",
      "dim angle e1 e2 60",
      "dim dy x6 x2 #0"
    ];
    hex_sketch.dimensions = [0.25 in];
    module Geometry.Operations.ExtrudeCut socket;
    socket.solid = hole2_cut.solid;
    socket.profile = hex_sketch.profile;
    socket.plane = hex_sketch.plane;
    socket.distance = 0.3 in;
  }
}

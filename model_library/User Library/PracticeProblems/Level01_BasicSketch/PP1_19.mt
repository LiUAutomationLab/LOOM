MT PP1_19 {
  descriptor { usage Template; }
  naturalLanguage { summary "Practice problem 1.19 (basic sketch and extrusion): a 5 mm angle bracket, a 75 x 40 base with a chamfered corner and two 8 mm holes, a 35 mm back wall with an R25 rounded corner, and a sloped 20 to 12 mm side web. Expected volume 26719 mm3."; }
  methodSignature {
    output Solid solid source algorithm.body.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Planes.StandardPlane plane_xy;
    plane_xy.orientation = "XY";
    module Geometry.Planes.StandardPlane plane_xz;
    plane_xz.orientation = "XZ";
    module Geometry.Planes.StandardPlane plane_yz;
    plane_yz.orientation = "YZ";

    // base plate: 75 x 40 with a 15 x 15 chamfer at the front right corner and two 8 mm holes
    module Geometry.Sketches.Sketch base_sketch;
    base_sketch.plane = plane_xy.plane;
    base_sketch.entities = [
      "point b1 0mm 0mm",
      "point b2 75mm 0mm",
      "point b3 75mm 25mm",
      "point b4 60mm 40mm",
      "point b5 0mm 40mm",
      "line k1 b1 b2",
      "line k2 b2 b3",
      "line k3 b3 b4",
      "line k4 b4 b5",
      "line k5 b5 b1",
      "horizontal k1",
      "vertical k2",
      "horizontal k4",
      "vertical k5",
      "coincident O b1",
      "dim dx b1 b2 #0",
      "dim dy b1 b5 #1",
      "dim dy b2 b3 #2",
      "dim dx b5 b4 #3",
      "point h1 20mm 25mm",
      "circle hole1 h1 4mm",
      "point h2 55mm 25mm",
      "circle hole2 h2 4mm",
      "dim dx b1 h2 #4",
      "dim dx h1 h2 #5",
      "dim dy b1 h1 #2",
      "dim dy b1 h2 #2",
      "dim radius hole1 #6",
      "dim radius hole2 #6"
    ];
    base_sketch.dimensions = [
      75 mm,
      40 mm,
      25 mm,
      60 mm,
      55 mm,
      35 mm,
      4 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile base;
    base.profile = base_sketch.profile;
    base.plane = base_sketch.plane;
    base.distance = 5 mm;

    // back wall: 75 x 35 with an R25 round at the top right, 5 mm thick
    module Geometry.Sketches.Sketch wall_sketch;
    wall_sketch.plane = plane_xz.plane;
    wall_sketch.entities = [
      "point w1 0mm 0mm",
      "point w2 75mm 0mm",
      "point w3 75mm 10mm",
      "point wc 50mm 10mm",
      "point w4 50mm 35mm",
      "point w5 0mm 35mm",
      "line j1 w1 w2",
      "line j2 w2 w3",
      "arc j3 wc w3 w4",
      "line j4 w4 w5",
      "line j5 w5 w1",
      "horizontal j1",
      "vertical j2",
      "horizontal j4",
      "vertical j5",
      "coincident O w1",
      "dim dx w1 w2 #0",
      "dim dy w1 w5 #1",
      "dim radius j3 #2",
      "dim dx wc w2 #2",
      "dim dy wc w4 #2"
    ];
    wall_sketch.dimensions = [
      75 mm,
      35 mm,
      25 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile wall;
    wall.profile = wall_sketch.profile;
    wall.plane = wall_sketch.plane;
    wall.distance = -5 mm;

    // side web: 20 mm high at the wall, sloping to 12 mm over the front 21 mm, 5 mm thick
    module Geometry.Sketches.Sketch web_sketch;
    web_sketch.plane = plane_yz.plane;
    web_sketch.entities = [
      "point s1 5mm 0mm",
      "point s2 40mm 0mm",
      "point s3 40mm 12mm",
      "point s4 19mm 20mm",
      "point s5 5mm 20mm",
      "line g1 s1 s2",
      "line g2 s2 s3",
      "line g3 s3 s4",
      "line g4 s4 s5",
      "line g5 s5 s1",
      "horizontal g1",
      "vertical g2",
      "horizontal g4",
      "vertical g5",
      "dim dx O s1 #0",
      "dim dy O s1 #4",
      "dim dx O s2 #1",
      "dim dy s2 s3 #2",
      "dim dy s1 s5 #3",
      "dim dx s4 s3 #5"
    ];
    web_sketch.dimensions = [
      5 mm,
      40 mm,
      12 mm,
      20 mm,
      0 mm,
      21 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile web;
    web.profile = web_sketch.profile;
    web.plane = web_sketch.plane;
    web.distance = 5 mm;

    module Geometry.Boolean.BooleanUnion base_wall;
    base_wall.target = base.solid;
    base_wall.tool = wall.solid;
    module Geometry.Boolean.BooleanUnion body;
    body.target = base_wall.solid;
    body.tool = web.solid;
  }
}

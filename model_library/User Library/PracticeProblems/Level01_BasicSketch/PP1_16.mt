MT PP1_16 {
  descriptor { usage Template; }
  naturalLanguage { summary "Practice problem 1.16 (basic sketch and extrusion): a 125 x 60 x 15 base with a 40 mm round-topped lug at the front, its 20 mm bore 35 up and 50 from the left end, 40 deep. Origin at the front-left-bottom corner. Expected volume 157066 mm3."; }
  methodSignature {
    output Solid solid source algorithm.body.solid;
  }
  configuration { }
  algorithm {
    // Front plane: u = +X, v = +Z, normal -Y; a negative distance extrudes towards +Y (the back).
    module Geometry.Planes.StandardPlane plane_xz;
    plane_xz.orientation = "XZ";
    module Geometry.Sketches.Sketch base_sketch;
    base_sketch.plane = plane_xz.plane;
    base_sketch.entities = [
      "point p1 0mm 0mm",
      "point p2 125mm 0mm",
      "point p3 125mm 15mm",
      "point p4 0mm 15mm",
      "line l1 p1 p2",
      "line l2 p2 p3",
      "line l3 p3 p4",
      "line l4 p4 p1",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "vertical l4",
      "coincident O p1",
      "dim dx p1 p2 #0",
      "dim dy p1 p4 #1"
    ];
    base_sketch.dimensions = [125 mm, 15 mm];
    module Geometry.Solids.ExtrudeClosedProfile base;
    base.profile = base_sketch.profile;
    base.plane = base_sketch.plane;
    base.distance = -60 mm;
    // Lug: straight sides tangent to the R20 top arc, standing on the base, with the 20 mm bore.
    module Geometry.Sketches.Sketch lug_sketch;
    lug_sketch.plane = plane_xz.plane;
    lug_sketch.entities = [
      "point q1 30mm 15mm",
      "point q2 70mm 15mm",
      "point q3 70mm 35mm",
      "point q4 30mm 35mm",
      "point c 50mm 35mm",
      "line m1 q1 q2",
      "line m2 q2 q3",
      "arc top c q3 q4",
      "line m3 q4 q1",
      "horizontal m1",
      "vertical m2",
      "vertical m3",
      "horizontal q3 c",
      "horizontal q4 c",
      "circle bore c 10mm",
      "dim dx O c #0",
      "dim dy O c #1",
      "dim dy O q1 #2",
      "dim radius top #3",
      "dim radius bore #4"
    ];
    lug_sketch.dimensions = [50 mm, 35 mm, 15 mm, 20 mm, 10 mm];
    module Geometry.Solids.ExtrudeClosedProfile lug;
    lug.profile = lug_sketch.profile;
    lug.plane = lug_sketch.plane;
    lug.distance = -40 mm;
    module Geometry.Boolean.BooleanUnion body;
    body.target = base.solid;
    body.tool = lug.solid;
  }
}

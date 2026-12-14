MT PP1_07 {
  descriptor { usage Template; }
  naturalLanguage { summary "Practice problem 1.7 (basic sketch and extrusion): a 100 x 60 x 15 mm back plate with a 20 mm hole, a front L-shaped post and top bar 15 mm thick, a 15 mm base joining them and a tab with a 13 mm hole. Origin at the hole centre on the back plate's inner face. Expected volume 148172 mm3."; }
  methodSignature {
    output Solid solid source algorithm.hole.solid;
  }
  configuration { }
  algorithm {
    // Back plate: front plane (XZ, normal -Y), extruded 15 mm backwards (+Y)
    module Geometry.Planes.StandardPlane plane_xz;
    plane_xz.orientation = "XZ";
    module Geometry.Sketches.Sketch plate_sketch;
    plate_sketch.plane = plane_xz.plane;
    plate_sketch.entities = [
      "point p1 -50mm -30mm",
      "point p2 50mm -30mm",
      "point p3 50mm 30mm",
      "point p4 -50mm 30mm",
      "line l1 p1 p2",
      "line l2 p2 p3",
      "line l3 p3 p4",
      "line l4 p4 p1",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "vertical l4",
      "dim dx p1 O #0",
      "dim dx p1 p2 #1",
      "dim dy p1 O #2",
      "dim dy p1 p4 #3"
    ];
    plate_sketch.dimensions = [50 mm, 100 mm, 30 mm, 60 mm];
    module Geometry.Solids.ExtrudeClosedProfile plate;
    plate.profile = plate_sketch.profile;
    plate.plane = plate_sketch.plane;
    plate.distance = -15 mm;

    // Front post and top bar: one L sketch on a plane 53 mm in front of the plate's inner face, extruded 15 mm back
    module Geometry.Planes.OffsetPlane front_face;
    front_face.plane = plane_xz.plane;
    front_face.distance = 53 mm;
    module Geometry.Sketches.Sketch front_sketch;
    front_sketch.plane = front_face.plane;
    front_sketch.entities = [
      "point a1 -50mm 15mm",
      "point a2 25mm 15mm",
      "point a3 25mm -30mm",
      "point a4 50mm -30mm",
      "point a5 50mm 30mm",
      "point a6 -50mm 30mm",
      "line k1 a1 a2",
      "line k2 a2 a3",
      "line k3 a3 a4",
      "line k4 a4 a5",
      "line k5 a5 a6",
      "line k6 a6 a1",
      "horizontal k1",
      "vertical k2",
      "horizontal k3",
      "vertical k4",
      "horizontal k5",
      "vertical k6",
      "dim dx a6 O #0",
      "dim dx a6 a5 #1",
      "dim dx a3 a4 #2",
      "dim dy a3 a5 #3",
      "dim dy a1 a6 #4",
      "dim dy O a5 #5"
    ];
    front_sketch.dimensions = [50 mm, 100 mm, 25 mm, 60 mm, 15 mm, 30 mm];
    module Geometry.Solids.ExtrudeClosedProfile front;
    front.profile = front_sketch.profile;
    front.plane = front_sketch.plane;
    front.distance = -15 mm;

    // Base and tab: top plane moved down to the bottom face, extruded 15 mm up, with the 13 mm hole in the tab
    module Geometry.Planes.StandardPlane plane_xy;
    plane_xy.orientation = "XY";
    module Geometry.Planes.OffsetPlane bottom_face;
    bottom_face.plane = plane_xy.plane;
    bottom_face.distance = -30 mm;
    module Geometry.Sketches.Sketch base_sketch;
    base_sketch.plane = bottom_face.plane;
    base_sketch.entities = [
      "point b1 25mm -38mm",
      "point b2 50mm -38mm",
      "point b3 50mm -15mm",
      "point b4 75mm -15mm",
      "point b5 75mm 15mm",
      "point b6 50mm 15mm",
      "point b7 50mm 0mm",
      "point b8 25mm 0mm",
      "line n1 b1 b2",
      "line n2 b2 b3",
      "line n3 b3 b4",
      "line n4 b4 b5",
      "line n5 b5 b6",
      "line n6 b6 b7",
      "line n7 b7 b8",
      "line n8 b8 b1",
      "horizontal n1",
      "vertical n2",
      "horizontal n3",
      "vertical n4",
      "horizontal n5",
      "vertical n6",
      "horizontal n7",
      "vertical n8",
      "point hc 63mm 0mm",
      "circle h13 hc 6.5mm",
      "dim radius h13 #0",
      "dim dx b4 hc #1",
      "horizontal O hc",
      "dim dx b1 b2 #2",
      "dim dx b3 b4 #2",
      "dim dy b1 b8 #3",
      "dim dy b3 b5 #4",
      "dim dy b5 O #5",
      "horizontal b8 O",
      "dim dx O b2 #6",
      "dim dx O b7 #6"
    ];
    base_sketch.dimensions = [6.5 mm, -12 mm, 25 mm, 38 mm, 30 mm, -15 mm, 50 mm];
    module Geometry.Solids.ExtrudeClosedProfile base;
    base.profile = base_sketch.profile;
    base.plane = base_sketch.plane;
    base.distance = 15 mm;

    module Geometry.Boolean.BooleanUnion body;
    body.target = plate.solid;
    body.tool = front.solid;
    body.tools = [base.solid];

    // The 20 mm hole through the back plate
    module Geometry.Sketches.Sketch hole_sketch;
    hole_sketch.plane = plane_xz.plane;
    hole_sketch.entities = [
      "circle h20 O 10mm",
      "dim radius h20 #0"
    ];
    hole_sketch.dimensions = [10 mm];
    module Geometry.Operations.ExtrudeCut hole;
    hole.solid = body.solid;
    hole.profile = hole_sketch.profile;
    hole.plane = hole_sketch.plane;
    hole.distance = -15 mm;
  }
}

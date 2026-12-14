MT PP1_12 {
  descriptor { usage Template; }
  naturalLanguage { summary "Practice problem 1.12 (basic sketch and extrusion): an L-bracket 125 long, 75 deep and 65 high, 10 thick throughout, with a triangular 10 mm gusset at the left end and a 20 mm hole through the base. Origin at the back-left-bottom corner. Expected volume 177233 mm3."; }
  methodSignature {
    output Solid solid source algorithm.hole.solid;
  }
  configuration { }
  algorithm {
    // Side profile on the Right plane (u = +Y towards the back, v = +Z up); the back face is at Y = 0, the front at Y = -75.
    module Geometry.Planes.StandardPlane plane_yz;
    plane_yz.orientation = "YZ";
    module Geometry.Sketches.Sketch l_sketch;
    l_sketch.plane = plane_yz.plane;
    l_sketch.entities = [
      "point a 0mm 0mm",
      "point b -75mm 0mm",
      "point c -75mm 10mm",
      "point d -10mm 10mm",
      "point e -10mm 65mm",
      "point f 0mm 65mm",
      "line l1 a b",
      "line l2 b c",
      "line l3 c d",
      "line l4 d e",
      "line l5 e f",
      "line l6 f a",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "vertical l4",
      "horizontal l5",
      "vertical l6",
      "coincident O a",
      "dim dx b a #0",
      "dim dy a f #1",
      "dim dy b c #2",
      "dim dx e f #2"
    ];
    l_sketch.dimensions = [75 mm, 65 mm, 10 mm];
    module Geometry.Solids.ExtrudeClosedProfile bracket;
    bracket.profile = l_sketch.profile;
    bracket.plane = l_sketch.plane;
    bracket.distance = 125 mm;
    // Gusset: the triangle filling the inside corner, 10 thick at the left end (X 0..10).
    module Geometry.Sketches.Sketch rib_sketch;
    rib_sketch.plane = plane_yz.plane;
    rib_sketch.entities = [
      "point g1 -10mm 10mm",
      "point g2 -75mm 10mm",
      "point g3 -10mm 65mm",
      "line r1 g1 g2",
      "line r2 g2 g3",
      "line r3 g3 g1",
      "horizontal r1",
      "vertical r3",
      "dim dx g2 g1 #0",
      "dim dy g1 g3 #1",
      "dim dx O g1 #2",
      "dim dy O g1 #3"
    ];
    rib_sketch.dimensions = [65 mm, 55 mm, -10 mm, 10 mm];
    module Geometry.Solids.ExtrudeClosedProfile rib;
    rib.profile = rib_sketch.profile;
    rib.plane = rib_sketch.plane;
    rib.distance = 10 mm;
    module Geometry.Boolean.BooleanUnion body;
    body.target = bracket.solid;
    body.tool = rib.solid;
    // Hole: 20 mm, centred along the length (62.5) and 25 from the front edge.
    module Geometry.Planes.StandardPlane plane_xy;
    plane_xy.orientation = "XY";
    module Geometry.Sketches.Sketch hole_sketch;
    hole_sketch.plane = plane_xy.plane;
    hole_sketch.entities = [
      "point c 62.5mm -50mm",
      "circle h c 10mm",
      "dim dx O c #0",
      "dim dy O c #1",
      "dim radius h #2"
    ];
    hole_sketch.dimensions = [62.5 mm, -50 mm, 10 mm];
    module Geometry.Operations.ExtrudeCutThroughAll hole;
    hole.solid = body.solid;
    hole.profile = hole_sketch.profile;
    hole.plane = hole_sketch.plane;
  }
}

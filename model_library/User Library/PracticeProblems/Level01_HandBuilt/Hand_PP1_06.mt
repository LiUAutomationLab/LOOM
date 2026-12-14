MT Hand_PP1_06 {
  descriptor { usage Template; }
  naturalLanguage { summary "A new model: one point at the origin. Sketch or build from the Origin section of the Browser."; }
  methodSignature {
    output Point origin source algorithm.origin.point;
    output Solid extrude1 source algorithm.union_1.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Points.PointXYZ origin;
    origin.x = 0 m;
    origin.y = 0 m;
    origin.z = 0 m;
    module Geometry.Planes.StandardPlane plane_xy;
    plane_xy.orientation = "XY";
    module Geometry.Sketches.Sketch sketch_1;
    sketch_1.plane = plane_xy.plane;
    sketch_1.entities = [
      "point p1 -30mm -15mm",
      "point p2 30mm -15mm",
      "point p3 30mm 15mm",
      "point p4 -30mm 15mm",
      "line l1 p1 p2",
      "line l2 p2 p3",
      "line l3 p3 p4",
      "line l4 p4 p1",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "vertical l4",
      "point p5 0mm -15mm",
      "point p6 -30mm 0mm",
      "midpoint p5 l1",
      "vertical O p5",
      "midpoint p6 l4",
      "horizontal O p6",
      "dim dx p1 p2 #0",
      "dim dy p2 p3 #1",
      "fillet f1 l2 l3 #2",
      "fillet f2 l3 l4 #3",
      "fillet f3 l1 l4 #4",
      "fillet f4 l1 l2 #5",
      "point p7 -20mm 0mm",
      "circle c1 p7 4mm",
      "point p8 20mm 0mm",
      "circle c2 p8 4mm"
    ];
    sketch_1.dimensions = [
      60 mm,
      30 mm,
      8 mm,
      8 mm,
      8 mm,
      8 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_1;
    extrude_1.profile = sketch_1.profile;
    extrude_1.plane = sketch_1.plane;
    extrude_1.distance = 5 mm;
    module Geometry.Planes.StandardPlane plane_yz;
    plane_yz.orientation = "YZ";
    module Geometry.Sketches.Sketch sketch_2;
    sketch_2.plane = plane_yz.plane;
    sketch_2.entities = [
      "point p1 15mm 5mm",
      "point p2 4.758594mm 43.221555mm",
      "line l1 p1 p2",
      "point p3 -19.393mm 36.765mm",
      "point p4 -15mm 20.369mm",
      "line l2 p3 p4",
      "point p5 -15mm 5mm",
      "line l3 p4 p5",
      "vertical l3",
      "line l4 p5 p1",
      "horizontal l4",
      "point p6 -7.319mm 40mm fixed",
      "arc k1 p6 p2 p3",
      "circle c1 p6 4mm",
      "dim radius c1 #0"
    ];
    sketch_2.dimensions = [
      4 mm
    ];
    module Geometry.Solids.ExtrudeSymmetric extrude_2;
    extrude_2.profile = sketch_2.profile;
    extrude_2.plane = sketch_2.plane;
    extrude_2.distance = 9 mm;
    module Geometry.Sketches.Sketch sketch_3;
    sketch_3.plane = plane_yz.plane;
    sketch_3.entities = [
      "point p1 15mm 5mm",
      "point p2 6.386976mm 37.145005mm",
      "line l1 p1 p2",
      "point p3 -15mm 28.295mm",
      "point p4 -7.319mm 40mm fixed",
      "arc k1 p4 p2 p3 cw",
      "point p6 -15mm 5mm",
      "line l2 p3 p6",
      "vertical l2",
      "line l3 p6 p1",
      "horizontal l3",
      "fillet f1 l1 k1 #0",
      "fillet f2 k1 l2 #1"
    ];
    sketch_3.dimensions = [
      2 mm,
      2 mm
    ];
    module Geometry.Solids.ExtrudeSymmetric extrude_3;
    extrude_3.profile = sketch_3.profile;
    extrude_3.plane = sketch_3.plane;
    extrude_3.distance = 18 mm;
    module Geometry.Boolean.BooleanUnion union_1;
    union_1.target = extrude_3.solid;
    union_1.tool = extrude_2.solid;
    union_1.tools = [extrude_1.solid];
  }
}
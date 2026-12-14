MT Hand_PP1_14 {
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
      "point p1 -150mm -87.5mm fixed",
      "point p2 150mm -87.5mm",
      "point p3 150mm 87.5mm fixed",
      "point p4 -150mm 87.5mm",
      "line l1 p1 p2",
      "line l2 p2 p3",
      "line l3 p3 p4",
      "line l4 p4 p1",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "vertical l4",
      "fillet f1 l2 l3 #0",
      "fillet f2 l1 l2 #1",
      "fillet f3 l1 l4 #2",
      "fillet f4 l3 l4 #3",
      "point p5 130mm 67.5mm fixed",
      "circle c1 p5 10mm",
      "point p6 -130mm 67.5mm fixed",
      "circle c2 p6 10mm",
      "point p7 -130mm -67.5mm fixed",
      "circle c3 p7 10mm",
      "point p8 130mm -67.5mm fixed",
      "circle c4 p8 10mm"
    ];
    sketch_1.dimensions = [
      20 mm,
      20 mm,
      20 mm,
      20 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_1;
    extrude_1.profile = sketch_1.profile;
    extrude_1.plane = sketch_1.plane;
    extrude_1.distance = 10 mm;
    module Geometry.Planes.StandardPlane plane_yz;
    plane_yz.orientation = "YZ";
    module Geometry.Sketches.Sketch sketch_2;
    sketch_2.plane = plane_yz.plane;
    sketch_2.entities = [
      "point p1 -60mm 10mm fixed",
      "point p2 60mm 10mm",
      "point p3 60mm 75mm fixed",
      "point p4 -60mm 75mm",
      "line l1 p1 p2",
      "line l2 p2 p3",
      "line l3 p3 p4",
      "line l4 p4 p1",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "vertical l4",
      "point p5 0mm 55mm fixed",
      "circle c1 p5 12.5mm",
      "fillet f1 l2 l3 #0",
      "fillet f2 l3 l4 #1",
      "dim radius c1 #2"
    ];
    sketch_2.dimensions = [
      10 mm,
      10 mm,
      12.5 mm
    ];
    module Geometry.Solids.ExtrudeSymmetric extrude_2;
    extrude_2.profile = sketch_2.profile;
    extrude_2.plane = sketch_2.plane;
    extrude_2.distance = 10 mm;
    module Geometry.Boolean.BooleanUnion union_1;
    union_1.target = extrude_1.solid;
    union_1.tool = extrude_2.solid;
  }
}
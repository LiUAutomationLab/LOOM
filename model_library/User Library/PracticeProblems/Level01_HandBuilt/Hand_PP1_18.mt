MT Hand_PP1_18 {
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
      "point p1 -58mm 26mm fixed",
      "point p2 97mm 26mm",
      "point p3 97mm 58mm fixed",
      "point p4 -58mm 58mm",
      "line l1 p1 p2",
      "line l2 p2 p3",
      "line l3 p3 p4",
      "line l4 p4 p1",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "vertical l4",
      "point p5 -58mm -26mm fixed",
      "point p6 97mm -26mm",
      "point p7 97mm -58mm fixed",
      "point p8 -58mm -58mm",
      "line l5 p5 p6",
      "line l6 p6 p7",
      "line l7 p7 p8",
      "line l8 p8 p5",
      "horizontal l5",
      "vertical l6",
      "horizontal l7",
      "vertical l8"
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_1;
    extrude_1.profile = sketch_1.profile;
    extrude_1.plane = sketch_1.plane;
    extrude_1.distance = 20 mm;
    extrude_1.reverse = true;
    module Geometry.Sketches.Sketch sketch_2;
    sketch_2.plane = plane_xy.plane;
    sketch_2.entities = [
      "point p1 -50mm -50mm fixed",
      "point p2 50mm -50mm",
      "point p3 50mm 50mm fixed",
      "point p4 -50mm 50mm",
      "line l1 p1 p2",
      "line l2 p2 p3",
      "line l3 p3 p4",
      "line l4 p4 p1",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "vertical l4",
      "point p5 77mm 26mm fixed",
      "point p6 97mm 26mm",
      "point p7 97mm 58mm fixed",
      "point p8 77mm 58mm",
      "line l5 p5 p6",
      "line l6 p6 p7",
      "line l7 p7 p8",
      "line l8 p8 p5",
      "horizontal l5",
      "vertical l6",
      "horizontal l7",
      "vertical l8",
      "point p9 77mm -26mm fixed",
      "point p10 97mm -26mm",
      "point p11 97mm -58mm fixed",
      "point p12 77mm -58mm",
      "line l9 p9 p10",
      "line l10 p10 p11",
      "line l11 p11 p12",
      "line l12 p12 p9",
      "horizontal l9",
      "vertical l10",
      "horizontal l11",
      "vertical l12",
      "circle c1 O 22.5mm",
      "dim radius c1 #0"
    ];
    sketch_2.dimensions = [
      22.5 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_2;
    extrude_2.profile = sketch_2.profile;
    extrude_2.plane = sketch_2.plane;
    extrude_2.distance = 10 mm;
    module Geometry.Boolean.BooleanUnion union_1;
    union_1.target = extrude_1.solid;
    union_1.tool = extrude_2.solid;
  }
}
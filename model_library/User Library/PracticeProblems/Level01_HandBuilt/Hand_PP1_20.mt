MT Hand_PP1_20 {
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
      "circle c1 O 55mm",
      "circle c2 O 16mm",
      "dim radius c1 #0",
      "dim radius c2 #1"
    ];
    sketch_1.dimensions = [
      55 mm,
      16 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_1;
    extrude_1.profile = sketch_1.profile;
    extrude_1.plane = sketch_1.plane;
    extrude_1.distance = 10 mm;
    module Geometry.Sketches.Sketch sketch_2;
    sketch_2.plane = plane_xy.plane;
    sketch_2.entities = [
      "point p1 -47.3392mm 16mm fixed",
      "point p2 47.3392mm 16mm",
      "point p3 47.3392mm 28mm fixed",
      "point p4 -47.3392mm 28mm",
      "line l1 p1 p2",
      "line l2 p2 p3",
      "line l3 p3 p4",
      "line l4 p4 p1",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "vertical l4",
      "point p5 -47.3392mm -16mm fixed",
      "point p6 47.3392mm -16mm",
      "point p7 47.3392mm -28mm fixed",
      "point p8 -47.3392mm -28mm",
      "line l5 p5 p6",
      "line l6 p6 p7",
      "line l7 p7 p8",
      "line l8 p8 p5",
      "horizontal l5",
      "vertical l6",
      "horizontal l7",
      "vertical l8"
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_2;
    extrude_2.profile = sketch_2.profile;
    extrude_2.plane = sketch_2.plane;
    extrude_2.distance = 20 mm;
    extrude_2.reverse = true;
    module Geometry.Planes.OffsetPlane plane_1;
    plane_1.plane = sketch_2.plane;
    plane_1.distance = 10 mm;
    module Geometry.Sketches.Sketch sketch_3;
    sketch_3.plane = plane_1.plane;
    sketch_3.entities = [
      "point p1 16mm 47.3392mm fixed",
      "point p2 28mm 47.3392mm",
      "point p3 28mm -47.3392mm fixed",
      "point p4 16mm -47.3392mm",
      "line l1 p1 p2",
      "line l2 p2 p3",
      "line l3 p3 p4",
      "line l4 p4 p1",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "vertical l4",
      "point p5 -28mm 47.3392mm fixed",
      "point p6 -16mm 47.3392mm",
      "point p7 -16mm -47.3392mm fixed",
      "point p8 -28mm -47.3392mm",
      "line l5 p5 p6",
      "line l6 p6 p7",
      "line l7 p7 p8",
      "line l8 p8 p5",
      "horizontal l5",
      "vertical l6",
      "horizontal l7",
      "vertical l8"
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_3;
    extrude_3.profile = sketch_3.profile;
    extrude_3.plane = sketch_3.plane;
    extrude_3.distance = 20 mm;
    module Geometry.Boolean.BooleanUnion union_1;
    union_1.target = extrude_1.solid;
    union_1.tool = extrude_3.solid;
    union_1.tools = [extrude_2.solid];
  }
}
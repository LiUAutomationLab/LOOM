MT Hand_PP1_07 {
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
    module Geometry.Planes.StandardPlane plane_xz;
    plane_xz.orientation = "XZ";
    module Geometry.Sketches.Sketch sketch_1;
    sketch_1.plane = plane_xz.plane;
    sketch_1.entities = [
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
      "point p5 0mm -30mm",
      "point p6 -50mm 0mm",
      "midpoint p5 l1",
      "vertical O p5",
      "midpoint p6 l4",
      "horizontal O p6",
      "circle c1 O 10mm",
      "dim dx p1 p2 #0",
      "dim dy p2 p3 #1",
      "dim radius c1 #2"
    ];
    sketch_1.dimensions = [
      100 mm,
      60 mm,
      10 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_1;
    extrude_1.profile = sketch_1.profile;
    extrude_1.plane = sketch_1.plane;
    extrude_1.distance = 15 mm;
    extrude_1.reverse = true;
    module Geometry.Planes.OffsetPlane plane_1;
    plane_1.plane = sketch_1.plane;
    plane_1.distance = 38 mm;
    module Geometry.Sketches.Sketch sketch_2;
    sketch_2.plane = plane_1.plane;
    sketch_2.entities = [
      "point p1 -50mm 15mm",
      "point p2 25mm 15mm fixed",
      "line l1 p1 p2",
      "horizontal l1",
      "point p3 25mm -30mm",
      "line l2 p2 p3",
      "vertical l2",
      "point p4 50mm -30mm fixed",
      "line l3 p3 p4",
      "horizontal l3",
      "point p5 50mm 30mm",
      "line l4 p4 p5",
      "vertical l4",
      "point p6 -50mm 30mm fixed",
      "line l5 p5 p6",
      "horizontal l5",
      "line l6 p6 p1",
      "vertical l6"
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_2;
    extrude_2.profile = sketch_2.profile;
    extrude_2.plane = sketch_2.plane;
    extrude_2.distance = 15 mm;
    module Geometry.Planes.StandardPlane standard_plane1;
    module Geometry.Planes.OffsetPlane plane_2;
    plane_2.plane = standard_plane1.plane;
    plane_2.distance = -30 mm;
    module Geometry.Sketches.Sketch sketch_3;
    sketch_3.plane = plane_2.plane;
    sketch_3.entities = [
      "point p1 25mm -38mm fixed",
      "point p2 50mm -38mm",
      "line l1 p1 p2",
      "horizontal l1",
      "point p3 50mm -15mm fixed",
      "line l2 p2 p3",
      "vertical l2",
      "point p4 75mm -15mm",
      "line l3 p3 p4",
      "horizontal l3",
      "point p5 75mm 15mm fixed",
      "line l4 p4 p5",
      "vertical l4",
      "point p6 50mm 15mm",
      "line l5 p5 p6",
      "horizontal l5",
      "point p7 50mm 0mm fixed",
      "line l6 p6 p7",
      "vertical l6",
      "point p8 25mm 0mm",
      "line l7 p7 p8",
      "horizontal l7",
      "line l8 p8 p1",
      "vertical l8",
      "point p9 63mm 0mm fixed",
      "circle c1 p9 6.5mm",
      "dim radius c1 #0"
    ];
    sketch_3.dimensions = [
      6.5 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_3;
    extrude_3.profile = sketch_3.profile;
    extrude_3.plane = sketch_3.plane;
    extrude_3.distance = 15 mm;
    module Geometry.Boolean.BooleanUnion union_1;
    union_1.target = extrude_3.solid;
    union_1.tool = extrude_2.solid;
    union_1.tools = [extrude_1.solid];
  }
}
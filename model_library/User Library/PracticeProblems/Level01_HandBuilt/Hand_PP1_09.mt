MT Hand_PP1_09 {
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
      "point p1 -87.5mm -50mm fixed",
      "point p2 87.5mm -50mm",
      "point p3 87.5mm 50mm fixed",
      "point p4 -87.5mm 50mm",
      "line l1 p1 p2",
      "line l2 p2 p3",
      "line l3 p3 p4",
      "line l4 p4 p1",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "vertical l4"
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_1;
    extrude_1.profile = sketch_1.profile;
    extrude_1.plane = sketch_1.plane;
    extrude_1.distance = 55 mm;
    module Geometry.Sketches.Sketch sketch_2;
    sketch_2.plane = plane_xy.plane;
    sketch_2.entities = [
      "point p1 87.5mm 50mm fixed",
      "point p2 47.5mm 50mm",
      "point p3 47.5mm 28mm fixed",
      "point p4 87.5mm 28mm",
      "line l1 p1 p2",
      "line l2 p2 p3",
      "line l3 p3 p4",
      "line l4 p4 p1",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "vertical l4",
      "point p5 -87.5mm 50mm fixed",
      "point p6 -47.5mm 50mm",
      "point p7 -47.5mm 28mm fixed",
      "point p8 -87.5mm 28mm",
      "line l5 p5 p6",
      "line l6 p6 p7",
      "line l7 p7 p8",
      "line l8 p8 p5",
      "horizontal l5",
      "vertical l6",
      "horizontal l7",
      "vertical l8",
      "point p9 -87.5mm -50mm fixed",
      "point p10 -47.5mm -50mm",
      "point p11 -47.5mm -28mm fixed",
      "point p12 -87.5mm -28mm",
      "line l9 p9 p10",
      "line l10 p10 p11",
      "line l11 p11 p12",
      "line l12 p12 p9",
      "horizontal l9",
      "vertical l10",
      "horizontal l11",
      "vertical l12",
      "point p13 87.5mm -50mm fixed",
      "point p14 47.5mm -50mm",
      "point p15 47.5mm -28mm fixed",
      "point p16 87.5mm -28mm",
      "line l13 p13 p14",
      "line l14 p14 p15",
      "line l15 p15 p16",
      "line l16 p16 p13",
      "horizontal l13",
      "vertical l14",
      "horizontal l15",
      "vertical l16"
    ];
    module Geometry.Operations.ExtrudeCut cut_1;
    cut_1.solid = extrude_1.solid;
    cut_1.profile = sketch_2.profile;
    cut_1.plane = sketch_2.plane;
    cut_1.distance = 30 mm;
    module Geometry.Planes.OffsetPlane plane_1;
    plane_1.plane = sketch_2.plane;
    plane_1.distance = 55 mm;
    module Geometry.Sketches.Sketch sketch_3;
    sketch_3.plane = plane_1.plane;
    sketch_3.entities = [
      "point p1 87.5mm 50mm fixed",
      "point p2 47.5mm 50mm",
      "point p3 47.5mm 28mm fixed",
      "point p4 87.5mm 28mm",
      "line l1 p1 p2",
      "line l2 p2 p3",
      "line l3 p3 p4",
      "line l4 p4 p1",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "vertical l4",
      "point p5 -87.5mm 50mm fixed",
      "point p6 -47.5mm 50mm",
      "point p7 -47.5mm 28mm fixed",
      "point p8 -87.5mm 28mm",
      "line l5 p5 p6",
      "line l6 p6 p7",
      "line l7 p7 p8",
      "line l8 p8 p5",
      "horizontal l5",
      "vertical l6",
      "horizontal l7",
      "vertical l8",
      "point p9 -87.5mm -50mm fixed",
      "point p10 -47.5mm -50mm",
      "point p11 -47.5mm -28mm fixed",
      "point p12 -87.5mm -28mm",
      "line l9 p9 p10",
      "line l10 p10 p11",
      "line l11 p11 p12",
      "line l12 p12 p9",
      "horizontal l9",
      "vertical l10",
      "horizontal l11",
      "vertical l12",
      "point p13 87.5mm -50mm fixed",
      "point p14 47.5mm -50mm",
      "point p15 47.5mm -28mm fixed",
      "point p16 87.5mm -28mm",
      "line l13 p13 p14",
      "line l14 p14 p15",
      "line l15 p15 p16",
      "line l16 p16 p13",
      "horizontal l13",
      "vertical l14",
      "horizontal l15",
      "vertical l16"
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_2;
    extrude_2.profile = sketch_3.profile;
    extrude_2.plane = sketch_3.plane;
    extrude_2.distance = 25 mm;
    module Geometry.Boolean.BooleanUnion union_1;
    union_1.target = extrude_2.solid;
    union_1.tool = cut_1.solid;
  }
}
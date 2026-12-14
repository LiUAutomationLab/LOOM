MT Hand_PP1_12 {
  descriptor { usage Template; }
  naturalLanguage { summary "A new model: one point at the origin. Sketch or build from the Origin section of the Browser."; }
  methodSignature {
    output Point origin source algorithm.origin.point;
    output Solid extrude1 source algorithm.cut_1.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Points.PointXYZ origin;
    origin.x = 0 m;
    origin.y = 0 m;
    origin.z = 0 m;
    module Geometry.Planes.StandardPlane plane_yz;
    plane_yz.orientation = "YZ";
    module Geometry.Sketches.Sketch sketch_1;
    sketch_1.plane = plane_yz.plane;
    sketch_1.entities = [
      "point p1 -75mm 0mm",
      "line l1 O p1",
      "horizontal l1",
      "point p2 -75mm 10mm fixed",
      "line l2 p1 p2",
      "vertical l2",
      "point p3 -10mm 10mm",
      "line l3 p2 p3",
      "horizontal l3",
      "point p4 -10mm 65mm fixed",
      "line l4 p3 p4",
      "vertical l4",
      "point p5 0mm 65mm",
      "line l5 p4 p5",
      "horizontal l5",
      "line l6 p5 O",
      "vertical l6"
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_1;
    extrude_1.profile = sketch_1.profile;
    extrude_1.plane = sketch_1.plane;
    extrude_1.distance = 125 mm;
    module Geometry.Sketches.Sketch sketch_2;
    sketch_2.plane = plane_yz.plane;
    sketch_2.entities = [
      "point p1 -10mm 10mm fixed",
      "point p2 -75mm 10mm",
      "line l1 p1 p2",
      "horizontal l1",
      "point p3 -10mm 65mm",
      "line l2 p2 p3",
      "line l3 p3 p1",
      "vertical l3",
      "dim dx p2 p1 #0",
      "dim dy p1 p3 #1"
    ];
    sketch_2.dimensions = [
      65 mm,
      55 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_2;
    extrude_2.profile = sketch_2.profile;
    extrude_2.plane = sketch_2.plane;
    extrude_2.distance = 10 mm;
    module Geometry.Boolean.BooleanUnion union_1;
    union_1.target = extrude_1.solid;
    union_1.tool = extrude_2.solid;
    module Geometry.Planes.StandardPlane plane_xy;
    plane_xy.orientation = "XY";
    module Geometry.Sketches.Sketch sketch_3;
    sketch_3.plane = plane_xy.plane;
    sketch_3.entities = [
      "point p1 62.5mm -50mm fixed",
      "circle c1 p1 10mm",
      "dim radius c1 #0"
    ];
    sketch_3.dimensions = [
      10 mm
    ];
    module Geometry.Operations.ExtrudeCut cut_1;
    cut_1.solid = union_1.solid;
    cut_1.profile = sketch_3.profile;
    cut_1.plane = sketch_3.plane;
    cut_1.distance = 10 mm;
  }
}
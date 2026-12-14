MT Hand_PP1_11 {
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
      "point p1 -62.5mm -27.5mm fixed",
      "point p2 62.5mm -27.5mm",
      "point p3 62.5mm 27.5mm fixed",
      "point p4 -62.5mm 27.5mm",
      "line l1 p1 p2",
      "line l2 p2 p3",
      "line l3 p3 p4",
      "line l4 p4 p1",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "vertical l4",
      "point p5 -37.5mm 0mm fixed",
      "circle c1 p5 7.5mm",
      "point p6 37.5mm 0mm fixed",
      "circle c2 p6 7.5mm",
      "dim radius c1 #0",
      "dim radius c2 #1"
    ];
    sketch_1.dimensions = [
      7.5 mm,
      7.5 mm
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
      "point p1 -10mm -27.5mm fixed",
      "point p2 -10mm 27.5mm",
      "line l1 p1 p2",
      "vertical l1",
      "point p3 -55mm -12.5mm fixed",
      "line l2 p2 p3",
      "point p4 -55mm -27.5mm",
      "line l3 p3 p4",
      "vertical l3",
      "line l4 p4 p1",
      "horizontal l4",
      "dim dy p1 p2 #0"
    ];
    sketch_2.dimensions = [
      55 mm
    ];
    module Geometry.Solids.ExtrudeSymmetric extrude_2;
    extrude_2.profile = sketch_2.profile;
    extrude_2.plane = sketch_2.plane;
    extrude_2.distance = 20 mm;
    module Geometry.Boolean.BooleanUnion union_1;
    union_1.target = extrude_1.solid;
    union_1.tool = extrude_2.solid;
  }
}
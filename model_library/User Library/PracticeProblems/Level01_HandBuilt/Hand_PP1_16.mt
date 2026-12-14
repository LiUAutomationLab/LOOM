MT Hand_PP1_16 {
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
      "point p1 125mm 0mm",
      "point p2 125mm 15mm fixed",
      "point p3 0mm 15mm",
      "line l1 O p1",
      "line l2 p1 p2",
      "line l3 p2 p3",
      "line l4 p3 O",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "vertical l4"
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_1;
    extrude_1.profile = sketch_1.profile;
    extrude_1.plane = sketch_1.plane;
    extrude_1.distance = 60 mm;
    extrude_1.reverse = true;
    module Geometry.Sketches.Sketch sketch_2;
    sketch_2.plane = plane_xz.plane;
    sketch_2.entities = [
      "point p1 30mm 15mm",
      "point p2 70mm 15mm",
      "point p3 70mm 35mm",
      "point p4 30mm 35mm",
      "line l1 p1 p2",
      "line l2 p2 p3",
      "line l3 p3 p4",
      "line l4 p4 p1",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "vertical l4",
      "point p5 50mm 35mm",
      "circle c1 p5 20mm",
      "point p6 50mm 35mm",
      "circle c2 p6 10mm",
      "dim radius c1 #0"
    ];
    sketch_2.dimensions = [
      20 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_2;
    extrude_2.profile = sketch_2.profile;
    extrude_2.plane = sketch_2.plane;
    extrude_2.distance = 40 mm;
    extrude_2.reverse = true;
    module Geometry.Boolean.BooleanUnion union_1;
    union_1.target = extrude_1.solid;
    union_1.tool = extrude_2.solid;
  }
}
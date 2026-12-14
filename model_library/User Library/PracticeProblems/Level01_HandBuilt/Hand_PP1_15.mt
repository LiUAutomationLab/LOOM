MT Hand_PP1_15 {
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
      "point p1 40mm 0mm",
      "line l1 O p1",
      "horizontal l1",
      "point p2 40mm 65mm",
      "line l2 p1 p2",
      "vertical l2",
      "point p3 27.3205mm 65mm",
      "line l3 p2 p3",
      "horizontal l3",
      "point p4 10mm 35mm",
      "line l4 p3 p4",
      "point p5 10mm 14mm",
      "line l5 p4 p5",
      "vertical l5",
      "point p6 0mm 14mm",
      "line l6 p5 p6",
      "horizontal l6",
      "line l7 p6 O",
      "vertical l7"
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_1;
    extrude_1.profile = sketch_1.profile;
    extrude_1.plane = sketch_1.plane;
    extrude_1.distance = 20 mm;
    module Geometry.Planes.OffsetPlane plane_1;
    plane_1.plane = sketch_1.plane;
    plane_1.distance = 20 mm;
    module Geometry.Sketches.Sketch sketch_2;
    sketch_2.plane = plane_1.plane;
    sketch_2.entities = [
      "point p1 27.3205mm 65mm",
      "point p2 72.3205mm 65mm",
      "line l1 p1 p2",
      "horizontal l1",
      "point p3 75.2788mm 51.6558mm",
      "line l2 p2 p3",
      "point p4 27.3205mm 29.2925mm",
      "line l3 p3 p4",
      "line l4 p4 p1",
      "vertical l4",
      "point p5 72.3205mm 58mm",
      "circle c1 p5 7mm",
      "point p6 72.3205mm 58mm",
      "circle c2 p6 3mm",
      "dim radius c1 #0",
      "dim radius c2 #1"
    ];
    sketch_2.dimensions = [
      7 mm,
      3 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_2;
    extrude_2.profile = sketch_2.profile;
    extrude_2.plane = sketch_2.plane;
    extrude_2.distance = 5 mm;
    module Geometry.Sketches.Sketch sketch_3;
    sketch_3.plane = plane_xz.plane;
    sketch_3.entities = [
      "point p1 10mm 0mm",
      "point p2 55mm 0mm",
      "point p3 55mm 14mm",
      "point p4 10mm 14mm",
      "line l1 p1 p2",
      "line l2 p2 p3",
      "line l3 p3 p4",
      "line l4 p4 p1",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "vertical l4",
      "point p5 55mm 7mm",
      "circle c1 p5 7mm",
      "point p6 55mm 7mm",
      "circle c2 p6 3.5mm",
      "dim radius c1 #0",
      "dim radius c2 #1"
    ];
    sketch_3.dimensions = [
      7 mm,
      3.5 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_3;
    extrude_3.profile = sketch_3.profile;
    extrude_3.plane = sketch_3.plane;
    extrude_3.distance = 5 mm;
    extrude_3.reverse = true;
    module Geometry.Boolean.BooleanUnion union_1;
    union_1.target = extrude_1.solid;
    union_1.tool = extrude_3.solid;
    union_1.tools = [extrude_2.solid];
  }
}
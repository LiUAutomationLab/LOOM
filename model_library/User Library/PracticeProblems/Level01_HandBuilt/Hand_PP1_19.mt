MT Hand_PP1_19 {
  descriptor { usage Template; }
  naturalLanguage { summary "A new model: one point at the origin. Sketch or build from the Origin section of the Browser."; }
  methodSignature {
    output Point origin source algorithm.origin.point;
    output Solid extrude1 source algorithm.union_2.solid;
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
      "point p1 75mm 0mm",
      "line l1 O p1",
      "horizontal l1",
      "point p2 75mm 25mm fixed",
      "line l2 p1 p2",
      "vertical l2",
      "point p3 60mm 40mm fixed",
      "line l3 p2 p3",
      "point p4 0mm 40mm",
      "line l4 p3 p4",
      "horizontal l4",
      "line l5 p4 O",
      "vertical l5",
      "point p5 20mm 25mm fixed",
      "circle c1 p5 4mm",
      "point p6 55mm 25mm fixed",
      "circle c2 p6 4mm",
      "dim radius c1 #0",
      "dim radius c2 #1"
    ];
    sketch_1.dimensions = [
      4 mm,
      4 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_1;
    extrude_1.profile = sketch_1.profile;
    extrude_1.plane = sketch_1.plane;
    extrude_1.distance = 5 mm;
    module Geometry.Planes.StandardPlane plane_xz;
    plane_xz.orientation = "XZ";
    module Geometry.Sketches.Sketch sketch_2;
    sketch_2.plane = plane_xz.plane;
    sketch_2.entities = [
      "point p1 75mm 0mm",
      "point p2 75mm 35mm fixed",
      "point p3 0mm 35mm",
      "line l1 O p1",
      "line l2 p1 p2",
      "line l3 p2 p3",
      "line l4 p3 O",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "vertical l4",
      "fillet f1 l2 l3 #0"
    ];
    sketch_2.dimensions = [
      25 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_2;
    extrude_2.profile = sketch_2.profile;
    extrude_2.plane = sketch_2.plane;
    extrude_2.distance = 5 mm;
    extrude_2.reverse = true;
    module Geometry.Planes.StandardPlane plane_yz;
    plane_yz.orientation = "YZ";
    module Geometry.Sketches.Sketch sketch_3;
    sketch_3.plane = plane_yz.plane;
    sketch_3.entities = [
      "point p1 5mm 0mm fixed",
      "point p2 40mm 0mm",
      "line l1 p1 p2",
      "horizontal l1",
      "point p3 40mm 12mm fixed",
      "line l2 p2 p3",
      "vertical l2",
      "point p4 19mm 20mm fixed",
      "line l3 p3 p4",
      "point p5 5mm 20mm",
      "line l4 p4 p5",
      "horizontal l4",
      "line l5 p5 p1",
      "vertical l5"
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_3;
    extrude_3.profile = sketch_3.profile;
    extrude_3.plane = sketch_3.plane;
    extrude_3.distance = 5 mm;
    module Geometry.Boolean.BooleanUnion union_1;
    union_1.target = extrude_1.solid;
    union_1.tool = extrude_3.solid;
    module Geometry.Boolean.BooleanUnion union_2;
    union_2.target = extrude_2.solid;
    union_2.tool = union_1.solid;
  }
}
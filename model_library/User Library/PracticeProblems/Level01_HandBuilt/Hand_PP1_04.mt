MT Hand_PP1_04 {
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
    module Geometry.Planes.StandardPlane plane_xy;
    plane_xy.orientation = "XY";
    module Geometry.Sketches.Sketch sketch_1;
    sketch_1.plane = plane_xy.plane;
    sketch_1.entities = [
      "circle c1 O 5.715mm",
      "dim radius c1 #0"
    ];
    sketch_1.dimensions = [
      5.715 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_1;
    extrude_1.profile = sketch_1.profile;
    extrude_1.plane = sketch_1.plane;
    extrude_1.distance = 11.43 mm;
    module Geometry.Planes.OffsetPlane plane_1;
    plane_1.plane = plane_xy.plane;
    plane_1.distance = 11.43 mm;
    module Geometry.Sketches.Sketch sketch_2;
    sketch_2.plane = plane_1.plane;
    sketch_2.entities = [
      "ellipse el1 O 20.32mm 6.35mm",
      "point p1 -15.875mm 0mm",
      "circle c1 p1 1.5875mm",
      "point p2 15.875mm 0mm",
      "circle c2 p2 1.5875mm",
      "dim radius c1 #0",
      "dim radius c2 #1"
    ];
    sketch_2.dimensions = [
      1.5875 mm,
      1.5875 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_2;
    extrude_2.profile = sketch_2.profile;
    extrude_2.plane = sketch_2.plane;
    extrude_2.distance = 3.81 mm;
    module Geometry.Boolean.BooleanUnion union_1;
    union_1.target = extrude_2.solid;
    union_1.tool = extrude_1.solid;
    module Geometry.Sketches.Sketch sketch_3;
    sketch_3.plane = plane_xy.plane;
    sketch_3.entities = [
      "point p1 3.666mm 0mm",
      "point p2 1.833mm 3.175mm",
      "line l1 p1 p2",
      "point p3 -1.833mm 3.175mm",
      "line l2 p2 p3",
      "point p4 -3.666mm 0mm",
      "line l3 p3 p4",
      "point p5 -1.833mm -3.175mm",
      "line l4 p4 p5",
      "point p6 1.833mm -3.175mm",
      "line l5 p5 p6",
      "line l6 p6 p1"
    ];
    module Geometry.Operations.ExtrudeCut cut_1;
    cut_1.solid = union_1.solid;
    cut_1.profile = sketch_3.profile;
    cut_1.plane = sketch_3.plane;
    cut_1.distance = 7.62 mm;
  }
}
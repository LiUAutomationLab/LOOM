MT Hand_PP1_03 {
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
      "circle c1 O 16mm",
      "dim radius c1 #0",
      "point p1 38mm 0mm",
      "circle c2 p1 9mm",
      "dim radius c2 #1",
      "dim dx O p1 #2",
      "horizontal O p1",
      "point p2 2.947mm 15.726258mm",
      "point p3 39.658mm 8.845962mm",
      "line l1 p2 p3",
      "point p4 2.947mm -15.726258mm",
      "point p5 39.658mm -8.845962mm",
      "line l2 p4 p5",
      "tangent l1 c1",
      "tangent l1 c2",
      "tangent l2 c1",
      "tangent l2 c2",
      "construction c1",
      "construction c2",
      "dim dx O p2 #3",
      "dim dx O p3 #4",
      "dim dx O p4 #5",
      "dim dx O p5 #6",
      "line l3 p3 p5",
      "line l4 p4 p2"
    ];
    sketch_1.dimensions = [
      16 mm,
      9 mm,
      38 mm,
      2.947 mm,
      39.658 mm,
      2.947 mm,
      39.658 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_1;
    extrude_1.profile = sketch_1.profile;
    extrude_1.plane = sketch_1.plane;
    extrude_1.distance = 6 mm;
    module Geometry.Sketches.Sketch sketch_2;
    sketch_2.plane = plane_xy.plane;
    sketch_2.entities = [
      "circle c1 O 16mm",
      "circle c2 O 10mm",
      "dim radius c1 #0",
      "dim radius c2 #1"
    ];
    sketch_2.dimensions = [
      16 mm,
      10 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_2;
    extrude_2.profile = sketch_2.profile;
    extrude_2.plane = sketch_2.plane;
    extrude_2.distance = 14 mm;
    module Geometry.Sketches.Sketch sketch_3;
    sketch_3.plane = plane_xy.plane;
    sketch_3.entities = [
      "point p1 38mm 0mm",
      "circle c1 p1 9mm",
      "circle c2 p1 3mm",
      "dim radius c1 #0",
      "dim radius c2 #1",
      "dim dx O p1 #2",
      "horizontal O p1"
    ];
    sketch_3.dimensions = [
      9 mm,
      3 mm,
      38 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_3;
    extrude_3.profile = sketch_3.profile;
    extrude_3.plane = sketch_3.plane;
    extrude_3.distance = 6 mm;
    module Geometry.Solids.ExtrudeClosedProfile extrude_4;
    extrude_4.profile = sketch_3.profile;
    extrude_4.plane = plane_xy.plane;
    extrude_4.distance = 24 mm;
    extrude_4.reverse = true;
    module Geometry.Boolean.BooleanUnion union_1;
    union_1.target = extrude_4.solid;
    union_1.tool = extrude_3.solid;
    union_1.tools = [extrude_1.solid, extrude_2.solid];
    module Geometry.Sketches.Sketch sketch_4;
    sketch_4.plane = plane_xy.plane;
    sketch_4.entities = [
      "circle c1 O 10mm",
      "point p1 38mm 0mm",
      "circle c2 p1 3mm",
      "dim radius c1 #0",
      "dim radius c2 #1",
      "dim dx O p1 #2",
      "horizontal O p1"
    ];
    sketch_4.dimensions = [
      10 mm,
      3 mm,
      38 mm
    ];
    module Geometry.Operations.ExtrudeCutThroughAll cut_1;
    cut_1.solid = union_1.solid;
    cut_1.profile = sketch_4.profile;
    cut_1.plane = sketch_4.plane;
  }
}
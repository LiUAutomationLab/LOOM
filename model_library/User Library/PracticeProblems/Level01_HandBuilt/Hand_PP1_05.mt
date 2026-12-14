MT Hand_PP1_05 {
  descriptor { usage Template; }
  naturalLanguage { summary "A new model: one point at the origin. Sketch or build from the Origin section of the Browser."; }
  methodSignature {
    output Point origin source algorithm.origin.point;
    output Solid extrude1 source algorithm.cut_2.solid;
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
      "point p1 -3.81mm 0mm",
      "circle c1 p1 10.16mm",
      "point p2 96.338mm 0mm",
      "circle c2 p2 10.16mm",
      "dim radius c1 #0",
      "dim radius c2 #1",
      "point p3 -3.81mm 5.08mm",
      "point p4 96.338mm 5.08mm",
      "point p5 96.338mm -5.08mm",
      "point p6 -3.81mm -5.08mm",
      "line l1 p3 p4",
      "line l2 p4 p5",
      "line l3 p5 p6",
      "line l4 p6 p3",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "vertical l4",
      "dim dx p6 p5 #2",
      "dim dy p6 p3 #3",
      "dim dx p3 O #4",
      "dim dy O p3 #5",
      "construction c1",
      "construction c2"
    ];
    sketch_1.dimensions = [
      10.16 mm,
      10.16 mm,
      100.148 mm,
      10.16 mm,
      3.81 mm,
      5.08 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_1;
    extrude_1.profile = sketch_1.profile;
    extrude_1.plane = sketch_1.plane;
    extrude_1.distance = 7.62 mm;
    module Geometry.Sketches.Sketch sketch_2;
    sketch_2.plane = plane_xy.plane;
    sketch_2.entities = [
      "point p1 -3.81mm 0mm",
      "circle c1 p1 10.16mm",
      "point p2 96.338mm 0mm",
      "circle c2 p2 10.16mm",
      "dim radius c1 #0",
      "dim radius c2 #1"
    ];
    sketch_2.dimensions = [
      10.16 mm,
      10.16 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_2;
    extrude_2.profile = sketch_2.profile;
    extrude_2.plane = sketch_2.plane;
    extrude_2.distance = 7.62 mm;
    module Geometry.Boolean.BooleanUnion union_1;
    union_1.target = extrude_2.solid;
    union_1.tool = extrude_1.solid;
    module Geometry.Sketches.Sketch sketch_3;
    sketch_3.plane = plane_xy.plane;
    sketch_3.entities = [
      "point p1 -20mm 12mm",
      "point p2 -10.16mm 12mm",
      "line l1 p1 p2",
      "horizontal l1",
      "point p3 -10.16mm 6.35mm",
      "line l2 p2 p3",
      "vertical l2",
      "point p4 -3.81mm 6.35mm",
      "line l3 p3 p4",
      "horizontal l3",
      "line l4 p4 O",
      "point p5 -3.81mm -6.35mm",
      "line l5 O p5",
      "point p6 -10.16mm -6.35mm",
      "line l6 p5 p6",
      "horizontal l6",
      "point p7 -10.16mm -12mm",
      "line l7 p6 p7",
      "vertical l7",
      "point p8 -20mm -12mm",
      "line l8 p7 p8",
      "horizontal l8",
      "line l9 p8 p1",
      "vertical l9",
      "dim dy O p3 #0",
      "dim dy p5 O #1",
      "dim dx p2 O #2",
      "dim dx p6 O #3",
      "dim dx p4 O #4",
      "dim dx p5 O #5"
    ];
    sketch_3.dimensions = [
      6.35 mm,
      6.35 mm,
      10.16 mm,
      10.16 mm,
      3.81 mm,
      3.81 mm
    ];
    module Geometry.Operations.ExtrudeCutThroughAll cut_1;
    cut_1.solid = union_1.solid;
    cut_1.profile = sketch_3.profile;
    cut_1.plane = sketch_3.plane;
    module Geometry.Sketches.Sketch sketch_4;
    sketch_4.plane = plane_xy.plane;
    sketch_4.entities = [
      "point p1 103.6705mm 0mm",
      "point p2 100.004mm 6.35mm",
      "line l1 p1 p2",
      "point p3 92.672mm 6.35mm",
      "line l2 p2 p3",
      "point p4 89.0055mm 0mm",
      "line l3 p3 p4",
      "point p5 92.672mm -6.35mm",
      "line l4 p4 p5",
      "point p6 100.004mm -6.35mm",
      "line l5 p5 p6",
      "line l6 p6 p1"
    ];
    module Geometry.Operations.ExtrudeCutThroughAll cut_2;
    cut_2.solid = cut_1.solid;
    cut_2.profile = sketch_4.profile;
    cut_2.plane = sketch_4.plane;
  }
}
MT Hand_PP1_01 {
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
    module Geometry.Planes.StandardPlane plane_xz;
    plane_xz.orientation = "XZ";
    module Geometry.Sketches.Sketch sketch_1;
    sketch_1.plane = plane_xz.plane;
    sketch_1.entities = [
      "point p1 60mm 0mm",
      "point p2 60mm 30mm",
      "point p3 0mm 30mm",
      "line l1 O p1",
      "line l2 p1 p2",
      "line l3 p2 p3",
      "line l4 p3 O",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "vertical l4",
      "dim dx O p1 #0",
      "dim dy p1 p2 #1"
    ];
    sketch_1.dimensions = [
      60 mm,
      30 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_1;
    extrude_1.profile = sketch_1.profile;
    extrude_1.plane = sketch_1.plane;
    extrude_1.distance = 28 mm;
    module Geometry.Sketches.Sketch sketch_2;
    sketch_2.plane = plane_xz.plane;
    sketch_2.entities = [
      "point p1 48mm 0mm",
      "line l1 O p1",
      "horizontal l1",
      "point p2 48mm 38mm",
      "line l2 p1 p2",
      "vertical l2",
      "point p3 32mm 38mm",
      "line l3 p2 p3",
      "horizontal l3",
      "point p4 32mm 50mm",
      "line l4 p3 p4",
      "vertical l4",
      "point p5 20mm 50mm",
      "line l5 p4 p5",
      "horizontal l5",
      "point p6 20mm 75mm",
      "line l6 p5 p6",
      "vertical l6",
      "point p7 0mm 75mm",
      "line l7 p6 p7",
      "horizontal l7",
      "line l8 p7 O",
      "vertical l8",
      "dim dx O p1 #0",
      "dim dy p1 p2 #1",
      "dim dx p3 p2 #2",
      "dim dy p3 p4 #3",
      "dim dx p5 p4 #4",
      "dim dy O p7 #5"
    ];
    sketch_2.dimensions = [
      48 mm,
      38 mm,
      16 mm,
      12 mm,
      12 mm,
      75 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_2;
    extrude_2.profile = sketch_2.profile;
    extrude_2.plane = sketch_2.plane;
    extrude_2.distance = 20 mm;
    module Geometry.Boolean.BooleanUnion union_1;
    union_1.target = extrude_2.solid;
    union_1.tool = extrude_1.solid;
    module Geometry.Sketches.Sketch sketch_3;
    sketch_3.plane = plane_xz.plane;
    sketch_3.entities = [
      "point p1 44mm 16mm fixed",
      "circle c1 p1 6mm",
      "dim diameter c1 #0"
    ];
    sketch_3.dimensions = [
      12 mm
    ];
    module Geometry.Operations.ExtrudeCutThroughAll cut_1;
    cut_1.solid = union_1.solid;
    cut_1.profile = sketch_3.profile;
    cut_1.plane = sketch_3.plane;
  }
}
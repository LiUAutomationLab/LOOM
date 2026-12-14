MT Hand_PP1_10 {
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
      "point p1 31.979mm 10.083mm fixed",
      "line l1 O p1",
      "point p2 19.074mm 51.014mm fixed",
      "line l2 p1 p2",
      "point p3 -19.074064mm 51.013799mm",
      "point p4 -31.979mm 10.083mm fixed",
      "line l3 p3 p4",
      "line l4 p4 O",
      "point p5 0mm 45mm fixed",
      "arc k1 p5 p2 p3",
      "tangent l3 k1"
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_1;
    extrude_1.profile = sketch_1.profile;
    extrude_1.plane = sketch_1.plane;
    extrude_1.distance = 10 mm;
    module Geometry.Planes.StandardPlane plane_xy;
    plane_xy.orientation = "XY";
    module Geometry.Planes.AnglePlane plane_1;
    plane_1.plane = plane_xy.plane;
    plane_1.axis = "V";
    plane_1.angle = -17.5 deg;
    module Geometry.Sketches.Sketch sketch_2;
    sketch_2.plane = plane_1.plane;
    sketch_2.entities = [
      "point p1 0mm 20mm fixed",
      "point p2 32mm 20mm",
      "point p3 32mm 56mm fixed",
      "point p4 0mm 56mm",
      "line l1 p1 p2",
      "line l2 p2 p3",
      "line l3 p3 p4",
      "line l4 p4 p1",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "vertical l4",
      "point p5 32mm 38mm fixed",
      "circle c1 p5 18mm",
      "point p6 32mm 38mm fixed",
      "circle c2 p6 11mm",
      "dim radius c1 #0",
      "dim radius c2 #1"
    ];
    sketch_2.dimensions = [
      18 mm,
      11 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_2;
    extrude_2.profile = sketch_2.profile;
    extrude_2.plane = sketch_2.plane;
    extrude_2.distance = 10 mm;
    module Geometry.Boolean.BooleanUnion union_1;
    union_1.target = extrude_1.solid;
    union_1.tool = extrude_2.solid;
    module Geometry.Planes.StandardPlane plane_yz;
    plane_yz.orientation = "YZ";
    module Geometry.Operations.MirrorFeature mirror_1;
    mirror_1.feature = union_1.solid;
    mirror_1.plane = plane_yz.plane;
    module Geometry.Sketches.Sketch sketch_3;
    sketch_3.plane = plane_xz.plane;
    sketch_3.entities = [
      "point p1 0mm 45mm fixed",
      "circle c1 p1 12.5mm",
      "dim radius c1 #0"
    ];
    sketch_3.dimensions = [
      12.5 mm
    ];
    module Geometry.Operations.ExtrudeCut cut_1;
    cut_1.solid = mirror_1.solid;
    cut_1.profile = sketch_3.profile;
    cut_1.plane = sketch_3.plane;
    cut_1.distance = 10 mm;
  }
}
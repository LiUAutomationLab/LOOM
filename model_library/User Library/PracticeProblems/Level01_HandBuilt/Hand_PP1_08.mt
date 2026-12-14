MT Hand_PP1_08 {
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
      "point p1 -100mm 0mm fixed",
      "point p2 100mm 0mm",
      "line l1 p1 p2",
      "horizontal l1",
      "point p3 100mm 50mm fixed",
      "line l2 p2 p3",
      "vertical l2",
      "point p4 75mm 50mm fixed",
      "line l3 p3 p4",
      "point p5 0mm 125mm fixed",
      "line l4 p4 p5",
      "point p6 -75mm 50mm fixed",
      "line l5 p5 p6",
      "point p7 -100mm 50mm",
      "line l6 p6 p7",
      "horizontal l6",
      "line l7 p7 p1",
      "vertical l7"
    ];
    module Geometry.Solids.ExtrudeSymmetric extrude_1;
    extrude_1.profile = sketch_1.profile;
    extrude_1.plane = sketch_1.plane;
    extrude_1.distance = 175 mm;
    module Geometry.Planes.StandardPlane plane_yz;
    plane_yz.orientation = "YZ";
    module Geometry.Sketches.Sketch sketch_2;
    sketch_2.plane = plane_yz.plane;
    sketch_2.entities = [
      "point p1 -37.5mm 50mm fixed",
      "point p2 37.5mm 50mm",
      "line l1 p1 p2",
      "horizontal l1",
      "point p3 37.5mm 100mm fixed",
      "line l2 p2 p3",
      "vertical l2",
      "point p4 22.5mm 100mm",
      "line l3 p3 p4",
      "horizontal l3",
      "point p5 22.5mm 65mm fixed",
      "line l4 p4 p5",
      "vertical l4",
      "point p6 -22.5mm 65mm",
      "line l5 p5 p6",
      "horizontal l5",
      "point p7 -22.5mm 100mm fixed",
      "line l6 p6 p7",
      "vertical l6",
      "point p8 -37.5mm 100mm",
      "line l7 p7 p8",
      "horizontal l7",
      "line l8 p8 p1",
      "vertical l8"
    ];
    module Geometry.Solids.ExtrudeSymmetric extrude_2;
    extrude_2.profile = sketch_2.profile;
    extrude_2.plane = sketch_2.plane;
    extrude_2.distance = 200 mm;
    module Geometry.Boolean.BooleanUnion union_1;
    union_1.target = extrude_2.solid;
    union_1.tool = extrude_1.solid;
  }
}
MT Hand_PP1_17 {
  descriptor { usage Template; }
  naturalLanguage { summary "A new model: one point at the origin. Sketch or build from the Origin section of the Browser."; }
  methodSignature {
    output Point origin source algorithm.origin.point;
    output Solid extrude1 source algorithm.extrude_1.solid;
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
      "point p1 9.1925mm -7.7135mm",
      "point p2 50.068mm 41mm",
      "line l1 p1 p2",
      "point p3 135mm 41mm",
      "line l2 p2 p3",
      "horizontal l2",
      "point p4 135mm 65mm",
      "line l3 p3 p4",
      "vertical l3",
      "point p5 38.8766mm 65mm",
      "line l4 p4 p5",
      "horizontal l4",
      "point p6 -9.1925mm 7.7135mm",
      "line l5 p5 p6",
      "line l6 p6 p1",
      "circle c1 O 12mm",
      "point p7 100mm 53mm",
      "circle c2 p7 5.5mm",
      "point p8 0mm 0mm",
      "circle c3 p8 5.5mm",
      "dim radius c1 #0",
      "dim radius c2 #1",
      "dim radius c3 #2"
    ];
    sketch_1.dimensions = [
      12 mm,
      5.5 mm,
      5.5 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_1;
    extrude_1.profile = sketch_1.profile;
    extrude_1.plane = sketch_1.plane;
    extrude_1.distance = 10 mm;
  }
}
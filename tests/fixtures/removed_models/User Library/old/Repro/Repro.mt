MT Repro {
  descriptor { usage Template; }
  naturalLanguage { summary "Test fixture for the UI browser tests: a 175 x 100 x 20 mm block on the XY plane, centred on the origin (corner at +87.5, +50 mm), and sketch2 a pocket outline on the same plane, not cut yet."; }
  methodSignature {
    output Point origin source algorithm.origin.point;
    output Solid solid source algorithm.extrude1.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Points.PointXYZ origin;
    origin.x = 0 m;
    origin.y = 0 m;
    origin.z = 0 m;
    module Geometry.Planes.StandardPlane plane_xy;
    plane_xy.orientation = "XY";
    module Geometry.Sketches.Sketch sketch1;
    sketch1.plane = plane_xy.plane;
    sketch1.entities = [
      "point p1 -87.5mm -50mm",
      "point p2 87.5mm -50mm",
      "point p3 87.5mm 50mm",
      "point p4 -87.5mm 50mm",
      "line l1 p1 p2",
      "line l2 p2 p3",
      "line l3 p3 p4",
      "line l4 p4 p1",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "vertical l4",
      "dim dx p1 p2 #0",
      "dim dy p2 p3 #1"
    ];
    sketch1.dimensions = [
      175 mm,
      100 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude1;
    extrude1.profile = sketch1.profile;
    extrude1.plane = sketch1.plane;
    extrude1.distance = 20 mm;
    module Geometry.Sketches.Sketch sketch2;
    sketch2.plane = plane_xy.plane;
    sketch2.entities = [
      "point q1 -40mm -25mm",
      "point q2 40mm -25mm",
      "point q3 40mm 25mm",
      "point q4 -40mm 25mm",
      "line m1 q1 q2",
      "line m2 q2 q3",
      "line m3 q3 q4",
      "line m4 q4 q1",
      "horizontal m1",
      "vertical m2",
      "horizontal m3",
      "vertical m4",
      "dim dx q1 q2 #0",
      "dim dy q2 q3 #1"
    ];
    sketch2.dimensions = [
      80 mm,
      50 mm
    ];
  }
}

MT Hand_PP1_13 {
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
    module Geometry.Planes.StandardPlane plane_xz;
    plane_xz.orientation = "XZ";
    module Geometry.Sketches.Sketch sketch_1;
    sketch_1.plane = plane_xz.plane;
    sketch_1.entities = [
      "point p1 30.863mm -14.0515mm",
      "point p2 58.701249mm -22.033574mm",
      "line l1 p1 p2",
      "point p3 61.789mm -12.5289mm",
      "point p4 36.475949mm -3.315841mm",
      "line l2 p3 p4",
      "point p5 -36.473136mm -3.315327mm",
      "point p6 -61.788597mm -12.530007mm",
      "line l3 p5 p6",
      "point p7 -58.700675mm -22.034732mm",
      "point p8 -30.863mm -14.0515mm",
      "line l4 p7 p8",
      "point p9 60.074901mm -17.225937mm",
      "arc k1 p9 p2 p3",
      "point p10 -60.079627mm -17.228761mm",
      "arc k2 p10 p6 p7",
      "point p11 2.389023mm 21.813918mm",
      "point p12 -2.38878mm 21.813733mm",
      "point p13 10.660385mm -16.934355mm",
      "point p14 -10.64912mm -16.941441mm",
      "point p15 0.000192mm 20mm",
      "arc k3 p15 p11 p12",
      "point p16 62.126932mm 67.16135mm",
      "arc k4 p16 p11 p4",
      "point p17 -62.12718mm 67.161167mm",
      "arc k5 p17 p5 p12",
      "arc k6 O p14 p13",
      "point p18 23.985798mm -38.086976mm",
      "arc k7 p18 p1 p13",
      "point p19 -23.985783mm -38.086971mm",
      "arc k8 p19 p14 p8",
      "circle c1 O 11.5mm",
      "dim radius k7 #0",
      "dim radius k8 #1",
      "dim radius c1 #2"
    ];
    sketch_1.dimensions = [
      25 mm,
      25 mm,
      11.5 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_1;
    extrude_1.profile = sketch_1.profile;
    extrude_1.plane = sketch_1.plane;
    extrude_1.distance = 5 mm;
  }
}
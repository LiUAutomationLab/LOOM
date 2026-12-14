MT PP1_11 {
  descriptor { usage Template; }
  naturalLanguage { summary "Practice problem 1.11 (basic sketch and extrusion): a 125 x 55 x 10 mm plate with two 15 mm holes 75 mm apart, and a 20 mm wide sloped rib standing 45 mm out from its centre (15 mm high at the tip, full height at the plate). Origin at the centre of the plate's back face. Expected volume 96716 mm3."; }
  methodSignature {
    output Solid solid source algorithm.body.solid;
  }
  configuration { }
  algorithm {
    // Plate with its two holes: front plane (normal -Y), extruded 10 mm toward the front
    module Geometry.Planes.StandardPlane plane_xz;
    plane_xz.orientation = "XZ";
    module Geometry.Sketches.Sketch plate_sketch;
    plate_sketch.plane = plane_xz.plane;
    plate_sketch.entities = [
      "point p1 -62.5mm -27.5mm",
      "point p2 62.5mm -27.5mm",
      "point p3 62.5mm 27.5mm",
      "point p4 -62.5mm 27.5mm",
      "line l1 p1 p2",
      "line l2 p2 p3",
      "line l3 p3 p4",
      "line l4 p4 p1",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "vertical l4",
      "dim dx p1 O #0",
      "dim dy p1 O #1",
      "dim dx p1 p2 #2",
      "dim dy p2 p3 #3",
      "point h1 -37.5mm 0mm",
      "point h2 37.5mm 0mm",
      "circle hole_l h1 7.5mm",
      "circle hole_r h2 7.5mm",
      "horizontal h1 O",
      "horizontal O h2",
      "dim dx h1 h2 #4",
      "dim dx h1 O #5",
      "dim radius hole_l #6",
      "equal hole_l hole_r"
    ];
    plate_sketch.dimensions = [62.5 mm, 27.5 mm, 125 mm, 55 mm, 75 mm, 37.5 mm, 7.5 mm];
    module Geometry.Solids.ExtrudeClosedProfile plate;
    plate.profile = plate_sketch.profile;
    plate.plane = plate_sketch.plane;
    plate.distance = 10 mm;

    // Rib: side profile on the right plane (u = +Y, v = +Z), from inside the plate out 45 mm past its front face, extruded 20 mm symmetric
    module Geometry.Planes.StandardPlane plane_yz;
    plane_yz.orientation = "YZ";
    module Geometry.Sketches.Sketch rib_sketch;
    rib_sketch.plane = plane_yz.plane;
    rib_sketch.entities = [
      "point r1 -10mm -27.5mm",
      "point r2 -10mm 27.5mm",
      "point r3 -55mm -12.5mm",
      "point r4 -55mm -27.5mm",
      "line k1 r1 r2",
      "line k2 r2 r3",
      "line k3 r3 r4",
      "line k4 r4 r1",
      "vertical k1",
      "vertical k3",
      "horizontal k4",
      "dim dx r1 O #0",
      "dim dy r1 r2 #1",
      "dim dy r1 O #2",
      "dim dx r4 O #3",
      "dim dy r4 r3 #4"
    ];
    rib_sketch.dimensions = [10 mm, 55 mm, 27.5 mm, 55 mm, 15 mm];
    module Geometry.Solids.ExtrudeSymmetric rib;
    rib.profile = rib_sketch.profile;
    rib.plane = rib_sketch.plane;
    rib.distance = 20 mm;

    module Geometry.Boolean.BooleanUnion body;
    body.target = plate.solid;
    body.tool = rib.solid;
  }
}

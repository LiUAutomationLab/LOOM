MT PP1_02 {
  descriptor {
    usage Template;
    hide_construction [
      "sketches",
      "profiles",
      "curves",
      "lines",
      "planes",
      "points"
    ];
  }
  naturalLanguage { summary "Practice problem 1.2 (basic sketch and extrusion): a 78 x 28 x 58 mm block with a 65 degree leaning tower, a stepped front (16 / 34 mm on an 18 mm deep part, 8 mm on the front 10 mm), a 5 x 36 mm slot through the tower and two 6 mm bosses, 6 mm high, on its top face. Expected volume 70039 mm3."; }
  methodSignature {
    output Solid solid source algorithm.bosses.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Planes.StandardPlane plane_xz;
    plane_xz.orientation = "XZ";

    // Side profile (front view): X along the 78, Z up, extruded 28 mm back (-Y).
    module Geometry.Sketches.Sketch base_sketch;
    base_sketch.plane = plane_xz.plane;
    base_sketch.entities = [
      "point p1 0mm 0mm",
      "point p2 78mm 0mm",
      "point p3 78mm 45.4989mm",
      "point p4 51.1914mm 58mm",
      "point p5 40mm 34mm",
      "point p6 24mm 34mm",
      "point p7 24mm 16mm",
      "point p8 0mm 16mm",
      "line l1 p1 p2",
      "line l2 p2 p3",
      "line l3 p3 p4",
      "line l4 p4 p5",
      "line l5 p5 p6",
      "line l6 p6 p7",
      "line l7 p7 p8",
      "line l8 p8 p1",
      "coincident O p1",
      "horizontal l1",
      "vertical l2",
      "perpendicular l3 l4",
      "horizontal l5",
      "vertical l6",
      "horizontal l7",
      "vertical l8",
      "dim dx p1 p2 #0",
      "dim dy p1 p4 #1",
      "dim dx p8 p7 #2",
      "dim dx p6 p5 #3",
      "dim dy p1 p8 #4",
      "dim dy p7 p6 #5",
      "dim angle l1 l4 65"
    ];
    base_sketch.dimensions = [78 mm, 58 mm, 24 mm, 16 mm, 16 mm, 18 mm];
    module Geometry.Solids.ExtrudeClosedProfile base;
    base.profile = base_sketch.profile;
    base.plane = base_sketch.plane;
    base.distance = 28 mm;

    // Front 10 mm: cut down to 8 mm, following the tower slope (sketched 18 mm back, cut forward).
    module Geometry.Planes.OffsetPlane strip_plane;
    strip_plane.plane = plane_xz.plane;
    strip_plane.distance = 18 mm;
    module Geometry.Sketches.Sketch strip_sketch;
    strip_sketch.plane = strip_plane.plane;
    strip_sketch.entities = [
      "point s1 0mm 8mm",
      "point s2 27.8762mm 8mm",
      "point s3 40mm 34mm",
      "point s4 24mm 34mm",
      "point s5 24mm 16mm",
      "point s6 0mm 16mm",
      "line k1 s1 s2",
      "line k2 s2 s3",
      "line k3 s3 s4",
      "line k4 s4 s5",
      "line k5 s5 s6",
      "line k6 s6 s1",
      "horizontal k1",
      "horizontal k3",
      "vertical k4",
      "horizontal k5",
      "vertical k6",
      "dim dy s1 s6 #0",
      "dim angle k1 k2 65"
    ];
    strip_sketch.dimensions = [8 mm];
    module Geometry.Operations.ExtrudeCutThroughAll strip;
    strip.solid = base.solid;
    strip.profile = strip_sketch.profile;
    strip.plane = strip_sketch.plane;
    strip.direction = "forward";

    // 5 mm slot along the tower, 15 mm from the slope edge of the top face, 36 mm down from it, through the 28.
    module Geometry.Sketches.Sketch slot_sketch;
    slot_sketch.plane = plane_xz.plane;
    slot_sketch.entities = [
      "point t1 64.786mm 51.6607mm",
      "point t2 69.3176mm 49.5476mm",
      "point t3 54.1034mm 16.9205mm",
      "point t4 49.5718mm 19.0336mm",
      "line n1 t1 t2",
      "line n2 t2 t3",
      "line n3 t3 t4",
      "line n4 t4 t1",
      "parallel n1 n3",
      "parallel n2 n4",
      "perpendicular n1 n2",
      "dim angle n2 65",
      "dim distance t1 t2 #0",
      "dim distance t2 t3 #1"
    ];
    slot_sketch.dimensions = [5 mm, 36 mm];
    module Geometry.Operations.ExtrudeCutThroughAll slot;
    slot.solid = strip.solid;
    slot.profile = slot_sketch.profile;
    slot.plane = slot_sketch.plane;

    // Bosses on the top face. Plane at the slope edge of the top face, normal along the tower (65 deg):
    // sketch U is +Y (depth), sketch V runs up the slope, so the top face is at negative V.
    module Geometry.Planes.PlaneOnFace top_plane;
    top_plane.x = 51.1914 mm;
    top_plane.y = 0 mm;
    top_plane.z = 58 mm;
    top_plane.nx = 0.4226183;
    top_plane.ny = 0;
    top_plane.nz = 0.9063078;
    module Geometry.Sketches.Sketch boss1_sketch;
    boss1_sketch.plane = top_plane.plane;
    boss1_sketch.entities = ["point c1 -7mm -7.5mm", "circle b1 c1 3mm", "dim radius b1 #0"];
    boss1_sketch.dimensions = [3 mm];
    module Geometry.Solids.ExtrudeClosedProfile boss_1;
    boss_1.profile = boss1_sketch.profile;
    boss_1.plane = boss1_sketch.plane;
    boss_1.distance = 6 mm;
    module Geometry.Sketches.Sketch boss2_sketch;
    boss2_sketch.plane = top_plane.plane;
    boss2_sketch.entities = ["point c2 -21mm -7.5mm", "circle b2 c2 3mm", "dim radius b2 #0"];
    boss2_sketch.dimensions = [3 mm];
    module Geometry.Solids.ExtrudeClosedProfile boss_2;
    boss_2.profile = boss2_sketch.profile;
    boss_2.plane = boss2_sketch.plane;
    boss_2.distance = 6 mm;
    module Geometry.Boolean.BooleanUnion with_boss1;
    with_boss1.target = slot.solid;
    with_boss1.tool = boss_1.solid;
    module Geometry.Boolean.BooleanUnion bosses;
    bosses.target = with_boss1.solid;
    bosses.tool = boss_2.solid;
  }
}

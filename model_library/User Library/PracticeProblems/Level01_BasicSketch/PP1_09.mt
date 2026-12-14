MT PP1_09 {
  descriptor { usage Template; }
  naturalLanguage { summary "Practice problem 1.9 (basic sketch and extrusion): a 175 x 100 x 55 mm block with a 40 x 22 x 30 mm notch cut from each bottom corner and a boss of the same 40 x 22 footprint, 25 mm high, on each top corner. Symmetric about the origin at the bottom centre. Expected volume 944900 mm3."; }
  methodSignature {
    output Solid solid source algorithm.bosses.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Planes.StandardPlane plane_xy;
    plane_xy.orientation = "XY";
    module Geometry.Planes.StandardPlane plane_xz;
    plane_xz.orientation = "XZ";
    module Geometry.Planes.StandardPlane plane_yz;
    plane_yz.orientation = "YZ";

    // Block: centred rectangle on the top plane, extruded 55 mm up
    module Geometry.Sketches.Sketch block_sketch;
    block_sketch.plane = plane_xy.plane;
    block_sketch.entities = [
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
      "dim dx p1 O #2",
      "dim dy p1 O #3",
      "dim dx p1 p2 #0",
      "dim dy p2 p3 #1"
    ];
    block_sketch.dimensions = [175 mm, 100 mm, 87.5 mm, 50 mm];
    module Geometry.Solids.ExtrudeClosedProfile block;
    block.profile = block_sketch.profile;
    block.plane = block_sketch.plane;
    block.distance = 55 mm;

    // One corner: a 40 x 22 rectangle in the corner, used for the notch (bottom) and the boss (top)
    module Geometry.Sketches.Sketch corner_sketch;
    corner_sketch.plane = plane_xy.plane;
    corner_sketch.entities = [
      "point c1 47.5mm 28mm",
      "point c2 87.5mm 28mm",
      "point c3 87.5mm 50mm",
      "point c4 47.5mm 50mm",
      "line k1 c1 c2",
      "line k2 c2 c3",
      "line k3 c3 c4",
      "line k4 c4 c1",
      "horizontal k1",
      "vertical k2",
      "horizontal k3",
      "vertical k4",
      "dim dx O c3 #0",
      "dim dy O c3 #1",
      "dim dx c1 c2 #2",
      "dim dy c2 c3 #3"
    ];
    corner_sketch.dimensions = [87.5 mm, 50 mm, 40 mm, 22 mm];
    module Geometry.Operations.ExtrudeCut notch;
    notch.solid = block.solid;
    notch.profile = corner_sketch.profile;
    notch.plane = corner_sketch.plane;
    notch.distance = 30 mm;
    module Geometry.Operations.MirrorFeature notches_yz;
    notches_yz.feature = notch.solid;
    notches_yz.plane = plane_yz.plane;
    // A mirror takes the whole cut so far (both corners of the pair), so one more mirror across the other plane makes the four corners;
    // mirroring again across the first plane lands on itself and is refused
    module Geometry.Operations.MirrorFeature notches_xz;
    notches_xz.feature = notches_yz.solid;
    notches_xz.plane = plane_xz.plane;

    module Geometry.Planes.OffsetPlane top_face;
    top_face.plane = plane_xy.plane;
    top_face.distance = 55 mm;
    module Geometry.Sketches.Sketch boss_sketch;
    boss_sketch.plane = top_face.plane;
    boss_sketch.entities = [
      "point c1 47.5mm 28mm",
      "point c2 87.5mm 28mm",
      "point c3 87.5mm 50mm",
      "point c4 47.5mm 50mm",
      "line k1 c1 c2",
      "line k2 c2 c3",
      "line k3 c3 c4",
      "line k4 c4 c1",
      "horizontal k1",
      "vertical k2",
      "horizontal k3",
      "vertical k4",
      "dim dx O c3 #0",
      "dim dy O c3 #1",
      "dim dx c1 c2 #2",
      "dim dy c2 c3 #3"
    ];
    boss_sketch.dimensions = [87.5 mm, 50 mm, 40 mm, 22 mm];
    module Geometry.Solids.ExtrudeClosedProfile boss_extrude;
    boss_extrude.profile = boss_sketch.profile;
    boss_extrude.plane = boss_sketch.plane;
    boss_extrude.distance = 25 mm;
    // The boss is copied to the other three corners (Mirror feature cannot mirror a mirrored boss again), then joined in one union
    module Geometry.Points.PointXYZ centre;
    centre.x = 0 mm; centre.y = 0 mm; centre.z = 0 mm;
    module Geometry.Operations.MirrorSolid boss_2;
    boss_2.solid = boss_extrude.solid;
    boss_2.point = centre.point;
    boss_2.nx = 1;
    boss_2.ny = 0;
    boss_2.nz = 0;
    module Geometry.Operations.MirrorSolid boss_3;
    boss_3.solid = boss_extrude.solid;
    boss_3.point = centre.point;
    boss_3.nx = 0;
    boss_3.ny = 1;
    boss_3.nz = 0;
    module Geometry.Operations.MirrorSolid boss_4;
    boss_4.solid = boss_2.solid;
    boss_4.point = centre.point;
    boss_4.nx = 0;
    boss_4.ny = 1;
    boss_4.nz = 0;
    module Geometry.Boolean.BooleanUnion bosses;
    bosses.target = notches_xz.solid;
    bosses.tool = boss_extrude.solid;
    bosses.tools = [boss_2.solid, boss_3.solid, boss_4.solid];
  }
}

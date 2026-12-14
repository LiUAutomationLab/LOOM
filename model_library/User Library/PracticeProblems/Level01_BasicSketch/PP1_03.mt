MT PP1_03 {
  descriptor { usage Template; }
  naturalLanguage { summary "Practice problem 1.3 (basic sketch and extrusion): a crank arm: a 32 mm ring with a 20 mm bore, 14 mm high, joined by a 6 mm tangent arm to an 18 mm post 38 mm away that hangs 24 mm below, with a 6 mm hole through it. Expected volume 16268 mm3."; }
  methodSignature {
    output Solid solid source algorithm.with_post.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Planes.StandardPlane plane_xy;
    plane_xy.orientation = "XY";

    // Arm: R16 arc round the ring centre, tangent lines, R9 arc round the post centre, with both bores as holes. 6 mm up.
    module Geometry.Sketches.Sketch arm_sketch;
    arm_sketch.plane = plane_xy.plane;
    arm_sketch.entities = [
      "point c1 0mm 0mm",
      "point c2 38mm 0mm",
      "point u1 2.9474mm 15.7262mm",
      "point u2 2.9474mm -15.7262mm",
      "point w1 39.6579mm 8.846mm",
      "point w2 39.6579mm -8.846mm",
      "arc a1 c1 u1 u2",
      "line t1 u2 w2",
      "arc a2 c2 w2 w1",
      "line t2 w1 u1",
      "circle bore c1 10mm",
      "circle pin c2 3mm",
      "coincident O c1",
      "horizontal c1 c2",
      "dim dx c1 c2 #0",
      "dim radius a1 #1",
      "dim radius a2 #2",
      "dim radius bore #3",
      "dim radius pin #4"
    ];
    arm_sketch.dimensions = [38 mm, 16 mm, 9 mm, 10 mm, 3 mm];
    module Geometry.Solids.ExtrudeClosedProfile arm;
    arm.profile = arm_sketch.profile;
    arm.plane = arm_sketch.plane;
    arm.distance = 6 mm;

    // Ring: 32 mm outside, 20 mm bore, 14 mm high.
    module Geometry.Sketches.Sketch ring_sketch;
    ring_sketch.plane = plane_xy.plane;
    ring_sketch.entities = [
      "point r0 0mm 0mm",
      "circle outer r0 16mm",
      "circle inner r0 10mm",
      "coincident O r0",
      "dim radius outer #0",
      "dim radius inner #1"
    ];
    ring_sketch.dimensions = [16 mm, 10 mm];
    module Geometry.Solids.ExtrudeClosedProfile ring;
    ring.profile = ring_sketch.profile;
    ring.plane = ring_sketch.plane;
    ring.distance = 14 mm;

    // Post: 18 mm with the 6 mm hole, 24 mm down from the arm's underside.
    module Geometry.Sketches.Sketch post_sketch;
    post_sketch.plane = plane_xy.plane;
    post_sketch.entities = [
      "point q0 38mm 0mm",
      "circle post_outer q0 9mm",
      "circle post_hole q0 3mm",
      "horizontal O q0",
      "dim dx O q0 #0",
      "dim radius post_outer #1",
      "dim radius post_hole #2"
    ];
    post_sketch.dimensions = [38 mm, 9 mm, 3 mm];
    module Geometry.Solids.ExtrudeClosedProfile post;
    post.profile = post_sketch.profile;
    post.plane = post_sketch.plane;
    post.distance = -24 mm;

    module Geometry.Boolean.BooleanUnion with_ring;
    with_ring.target = arm.solid;
    with_ring.tool = ring.solid;
    module Geometry.Boolean.BooleanUnion with_post;
    with_post.target = with_ring.solid;
    with_post.tool = post.solid;
  }
}

MT PP1_06 {
  descriptor { usage Template; }
  naturalLanguage { summary "Practice problem 1.6 (basic sketch and extrusion): a clevis bracket: a 60 x 30 x 5 mm plate (R8 corners, two 8 mm holes 40 apart) carrying an arm whose top edge runs at 15 degrees to a 25 mm lug 40 mm out with an 8 mm hole; the lug end is 9 mm thick inside R14 of the hole, the rest of the arm 18 mm, with R2 rounds where they meet. Expected volume 24032 mm3."; }
  methodSignature {
    output Solid solid source algorithm.with_tongue.solid;
  }
  configuration { }
  algorithm {
    // Origin at the centre of the plate's outer face; the arm stands up +Z from the plate's inner face (Z = 5 mm).
    module Geometry.Planes.StandardPlane plane_xy;
    plane_xy.orientation = "XY";
    module Geometry.Sketches.Sketch plate_sketch;
    plate_sketch.plane = plane_xy.plane;
    plate_sketch.entities = [
      "point k1 22mm -7mm",
      "point k2 22mm 7mm",
      "point k3 -22mm 7mm",
      "point k4 -22mm -7mm",
      "point q1 -22mm -15mm",
      "point q2 22mm -15mm",
      "point q3 30mm -7mm",
      "point q4 30mm 7mm",
      "point q5 22mm 15mm",
      "point q6 -22mm 15mm",
      "point q7 -30mm 7mm",
      "point q8 -30mm -7mm",
      "line s1 q1 q2",
      "arc r1 k1 q2 q3",
      "line s2 q3 q4",
      "arc r2 k2 q4 q5",
      "line s3 q5 q6",
      "arc r3 k3 q6 q7",
      "line s4 q7 q8",
      "arc r4 k4 q8 q1",
      "horizontal s1",
      "vertical s2",
      "horizontal s3",
      "vertical s4",
      "equal r1 r2",
      "equal r2 r3",
      "equal r3 r4",
      "dim radius r1 #0",
      "dim distance q3 q8 #1",
      "dim distance q1 q6 #2",
      "point h1 20mm 0mm",
      "point h2 -20mm 0mm",
      "circle hole1 h1 4mm",
      "circle hole2 h2 4mm",
      "point g1 0mm 10mm",
      "point g2 10mm 0mm",
      "axis gy O g1",
      "axis gx O g2",
      "vertical gy",
      "horizontal gx",
      "symmetric h1 h2 gy",
      "symmetric q1 q2 gy",
      "symmetric q1 q6 gx",
      "horizontal O h1",
      "dim dx h2 h1 #3",
      "dim radius hole1 #4",
      "dim radius hole2 #4"
    ];
    plate_sketch.dimensions = [8 mm, 60 mm, 30 mm, 40 mm, 4 mm];
    module Geometry.Solids.ExtrudeClosedProfile plate;
    plate.profile = plate_sketch.profile;
    plate.plane = plate_sketch.plane;
    plate.distance = 5 mm;

    // Arm side profile on the YZ plane (sketch U = Y across the 30, V = Z up from the plate), extruded symmetric about X = 0.
    module Geometry.Planes.StandardPlane plane_yz;
    plane_yz.orientation = "YZ";

    // Lug and tongue: the whole profile, 9 mm thick, with the 8 mm hole.
    module Geometry.Sketches.Sketch tongue_sketch;
    tongue_sketch.plane = plane_yz.plane;
    tongue_sketch.entities = [
      "point A 15mm 5mm",
      "point T1 4.754899mm 43.235238mm",
      "point T2 -19.393247mm 36.764762mm",
      "point B -15mm 20.368942mm",
      "point C -15mm 5mm",
      "point L -7.319174mm 40mm",
      "point Z0 0mm 5mm",
      "point Z1 0mm 10mm",
      "axis ax Z0 Z1",
      "vertical ax",
      "line top A T1",
      "arc lug L T1 T2",
      "line bottom T2 B",
      "line under B C",
      "line face C A",
      "circle pin L 4mm",
      "vertical under",
      "horizontal face",
      "parallel top bottom",
      "dim angle ax top 15",
      "dim dy C L #0",
      "dim radius lug #1",
      "dim radius pin #2",
      "dim distance C A #3",
      "coincident O Z0",
      "symmetric A C ax"
    ];
    tongue_sketch.dimensions = [35 mm, 12.5 mm, 4 mm, 30 mm];
    module Geometry.Solids.ExtrudeSymmetric tongue;
    tongue.profile = tongue_sketch.profile;
    tongue.plane = tongue_sketch.plane;
    tongue.distance = 9 mm;

    // Arm: 18 mm thick, from the plate out to R14 round the hole, its underside level with the plate edge (the lug's sloped
    // underside is on the 9 mm tongue only), with R2 rounds where the R14 arc meets the edges.
    module Geometry.Sketches.Sketch arm_sketch;
    arm_sketch.plane = plane_yz.plane;
    arm_sketch.entities = [
      "point A 15mm 5mm",
      "point C -15mm 5mm",
      "point L -7.319174mm 40mm",
      "point F1 5.947691mm 31.056271mm",
      "point F2 -13mm 25.042453mm",
      "point F1a 7.879543mm 31.573909mm",
      "point F2a -15mm 25.042453mm",
      "point F1b 4.289333mm 32.174237mm",
      "point F2b -12.289897mm 26.912146mm",
      "line top A F1a",
      "arc round1 F1 F1a F1b",
      "arc relief L F2b F1b",
      "arc round2 F2 F2b F2a",
      "line under F2a C",
      "line face C A",
      "vertical under",
      "horizontal face",
      "dim radius relief #0",
      "dim radius round1 #1",
      "dim radius round2 #1"
    ];
    arm_sketch.dimensions = [14 mm, 2 mm];
    module Geometry.Solids.ExtrudeSymmetric arm;
    arm.profile = arm_sketch.profile;
    arm.plane = arm_sketch.plane;
    arm.distance = 18 mm;

    module Geometry.Boolean.BooleanUnion with_arm;
    with_arm.target = plate.solid;
    with_arm.tool = arm.solid;
    module Geometry.Boolean.BooleanUnion with_tongue;
    with_tongue.target = with_arm.solid;
    with_tongue.tool = tongue.solid;
  }
}

MT PP1_13 {
  descriptor { usage Template; }
  naturalLanguage { summary "Practice problem 1.13 (basic sketch and extrusion): a 5 mm three-pointed plate round a 23 mm bore: two tapered arms 16 degrees below horizontal with R5 ends centred on a 125 mm circle, R75 flanks up to an R3 tip centred on the 40 mm hub circle, and R25 roots under the hub. Origin at the bore centre. Expected volume 9534 mm3."; }
  methodSignature {
    output Solid solid source algorithm.plate.solid;
  }
  configuration { }
  algorithm {
    // Front plane (u = X, v = Z). Each arm: centreline 16 degrees below horizontal through the bore centre, lower edge
    // parallel to it 5 below, upper edge 4 degrees off it; R5 end centred on the 125 circle. Each upper edge runs on into
    // an R75 arc that rounds over the R3 tip, whose centre is where the 40 hub circle crosses the vertical axis. Under the
    // hub, R25 arcs join the lower edges to the hub circle. There is no tangent rule or sketch fillet, so the tangent
    // points are worked out and written as coordinates; the radii and the end positions are dimensioned.
    module Geometry.Planes.StandardPlane plane_xz;
    plane_xz.orientation = "XZ";
    module Geometry.Sketches.Sketch plate_sketch;
    plate_sketch.plane = plane_xz.plane;
    plate_sketch.entities = [
      "point E1 60.078856mm -17.227335mm",
      "point E2 -60.078856mm -17.227335mm",
      "point a1 58.700669mm -22.033643mm",
      "point b1 61.788957mm -12.528872mm",
      "point a2 -58.700669mm -22.033643mm",
      "point b2 -61.788957mm -12.528872mm",
      "point K1 62.1274mm 67.161278mm",
      "point K2 -62.1274mm 67.161278mm",
      "point c1 36.475889mm -3.315669mm",
      "point c2 -36.475889mm -3.315669mm",
      "point F 0mm 20mm",
      "point t1 2.389515mm 21.813895mm",
      "point t2 -2.389515mm 21.813895mm",
      "point G1 23.972577mm -38.083009mm",
      "point G2 -23.972577mm -38.083009mm",
      "point g1 30.863511mm -14.051467mm",
      "point g2 -30.863511mm -14.051467mm",
      "point h1 10.654479mm -16.925782mm",
      "point h2 -10.654479mm -16.925782mm",
      "line low1 g1 a1",
      "arc end1 E1 a1 b1",
      "line up1 b1 c1",
      "arc k1 K1 c1 t1 cw",
      "arc tip F t1 t2",
      "arc k2 K2 t2 c2 cw",
      "line up2 c2 b2",
      "arc end2 E2 b2 a2",
      "line low2 a2 g2",
      "arc f2 G2 g2 h2 cw",
      "arc hub O h2 h1",
      "arc f1 G1 h1 g1 cw",
      "circle bore O 11.5mm",
      "dim radius end1 #0",
      "dim radius end2 #0",
      "dim radius hub #1",
      "dim radius k1 #2",
      "dim radius k2 #2",
      "dim radius f1 #3",
      "dim radius f2 #3",
      "dim radius tip #4",
      "dim radius bore #5",
      "dim distance O E1 #6",
      "dim distance O E2 #6"
    ];
    plate_sketch.dimensions = [5 mm, 20 mm, 75 mm, 25 mm, 3 mm, 11.5 mm, 62.5 mm];
    module Geometry.Solids.ExtrudeClosedProfile plate;
    plate.profile = plate_sketch.profile;
    plate.plane = plate_sketch.plane;
    plate.distance = 5 mm;
  }
}

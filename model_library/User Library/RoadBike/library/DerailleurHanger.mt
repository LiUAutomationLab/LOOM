MT DerailleurHanger {
  // A part of the RoadBike: drawn with the rear axle on the origin, x forward, y to the drive side, z up (the frame's own coordinates).
  descriptor { role Part; version "0.1"; usage Template; }

  naturalLanguage { summary "A replaceable aluminium derailleur hanger: a 4 mm plate sketched round the axle and hanging down behind it, set on the outside of the right dropout (y = 77 to 81 mm), drilled for the 12 mm thru-axle, tapped M10x1 for the rear derailleur's mounting bolt 30 mm below and 12 mm behind the axle, and drilled for two M4 screws into the dropout."; }

  methodSignature {
    values configuration;
    output Solid solid source algorithm.hanger.solid;
  }

  configuration { }

  algorithm {
    // ---- the plate: an outline round the axle, down to the derailleur boss, 4 mm thick on the dropout's outer face
    module Geometry.Planes.StandardPlane front;
    front.orientation = "XZ";
    module Geometry.Sketches.Sketch outline;
    outline.plane = front.plane;
    outline.entities = [
      "point a -24mm -40mm", "point b -2mm -42mm", "point c 26mm -8mm", "point d 26mm 10mm", "point e 6mm 14mm", "point f -14mm 8mm",
      "line l1 a b", "line l2 b c", "line l3 c d", "line l4 d e", "line l5 e f", "line l6 f a",
      "fillet r1 a 8mm", "fillet r2 b 8mm", "fillet r3 c 5mm", "fillet r4 d 5mm", "fillet r5 e 5mm", "fillet r6 f 8mm",
      "circle axleHole O 6mm"
    ];
    module Geometry.Solids.ExtrudeClosedProfile plate;
    plate.profile = outline.profile; plate.plane = front.plane;
    plate.startOffset = -0.081 m; plate.distance = 0.004 m;

    // ---- holes, from the outer face (y = 81 mm): the derailleur thread and two M4 clearance holes for the screws into the dropout
    module Geometry.Points.PointXYZ derailleurBoss;
    derailleurBoss.x = -0.012 m; derailleurBoss.y = 0.081 m; derailleurBoss.z = -0.03 m;
    module Geometry.Hardware.IsoTappedHole derailleurThread;
    derailleurThread.solid = plate.solid; derailleurThread.at = derailleurBoss.point; derailleurThread.size = "M10"; derailleurThread.pitch = "1";
    module Geometry.Points.PointXYZ screwLow;
    screwLow.x = 0.018 m; screwLow.y = 0.081 m; screwLow.z = -0.004 m;
    module Geometry.Hardware.HoleWizard lowScrewHole;
    lowScrewHole.solid = derailleurThread.solid; lowScrewHole.at = screwLow.point; lowScrewHole.size = "M4"; lowScrewHole.kind = "simple";
    module Geometry.Points.PointXYZ screwHigh;
    screwHigh.x = 0.016 m; screwHigh.y = 0.081 m; screwHigh.z = 0.007 m;
    module Geometry.Hardware.HoleWizard highScrewHole;
    highScrewHole.solid = lowScrewHole.solid; highScrewHole.at = screwHigh.point; highScrewHole.size = "M4"; highScrewHole.kind = "simple";

    module Geometry.Operations.AssignMaterial hanger;
    hanger.solid = highScrewHole.solid; hanger.material = "Aluminium 7075";
  }
}

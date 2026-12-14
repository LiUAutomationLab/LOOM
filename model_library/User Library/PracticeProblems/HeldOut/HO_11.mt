MT HO_11 {
  descriptor { version "0.1"; usage Instance; }
  naturalLanguage { summary "A held-out practice part for the step agent (docs/harness/20)."; }
  methodSignature {
    output Solid solid source algorithm.slot_2.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Points.PointXYZ p1; p1.x = 0 mm; p1.y = 0 mm; p1.z = 0 mm;
    module Geometry.Solids.Box plate;
    plate.corner = p1.point; plate.sizeX = 100 mm; plate.sizeY = 60 mm; plate.sizeZ = 6 mm;
    module Geometry.Points.DirectedPoint at_1; at_1.x = 50 mm; at_1.y = 20 mm; at_1.z = 6 mm; at_1.dx = 0; at_1.dy = 0; at_1.dz = 1;
    module Geometry.Hardware.HoleWizard slot_1;
    slot_1.solid = plate.solid; slot_1.at = at_1.point;
    slot_1.diameter = 8 mm; slot_1.depth = 8 mm; slot_1.slotLength = 30 mm; slot_1.slotAngle = 0 deg;
    module Geometry.Points.DirectedPoint at_2; at_2.x = 50 mm; at_2.y = 40 mm; at_2.z = 6 mm; at_2.dx = 0; at_2.dy = 0; at_2.dz = 1;
    module Geometry.Hardware.HoleWizard slot_2;
    slot_2.solid = slot_1.solid; slot_2.at = at_2.point;
    slot_2.diameter = 8 mm; slot_2.depth = 8 mm; slot_2.slotLength = 30 mm; slot_2.slotAngle = 0 deg;
  }
}

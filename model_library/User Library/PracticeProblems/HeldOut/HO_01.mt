MT HO_01 {
  descriptor { version "0.1"; usage Instance; }
  naturalLanguage { summary "A held-out practice part for the step agent (docs/harness/19)."; }
  methodSignature {
    output Solid solid source algorithm.bore.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Points.PointXYZ p1;
    p1.x = 0 mm; p1.y = 0 mm; p1.z = 0 mm;
    module Geometry.Solids.Box plate;
    plate.corner = p1.point;
    plate.sizeX = 120 mm; plate.sizeY = 80 mm; plate.sizeZ = 10 mm;
    module Geometry.Operations.HoleSolid corner_1;
    corner_1.solid = plate.solid;
    corner_1.x = 12 mm; corner_1.y = 12 mm; corner_1.z = 10 mm;
    corner_1.diameter = 9 mm; corner_1.depth = 12 mm;
    module Geometry.Operations.HoleSolid corner_2;
    corner_2.solid = corner_1.solid;
    corner_2.x = 108 mm; corner_2.y = 12 mm; corner_2.z = 10 mm;
    corner_2.diameter = 9 mm; corner_2.depth = 12 mm;
    module Geometry.Operations.HoleSolid corner_3;
    corner_3.solid = corner_2.solid;
    corner_3.x = 12 mm; corner_3.y = 68 mm; corner_3.z = 10 mm;
    corner_3.diameter = 9 mm; corner_3.depth = 12 mm;
    module Geometry.Operations.HoleSolid corner_4;
    corner_4.solid = corner_3.solid;
    corner_4.x = 108 mm; corner_4.y = 68 mm; corner_4.z = 10 mm;
    corner_4.diameter = 9 mm; corner_4.depth = 12 mm;
    module Geometry.Operations.HoleSolid bore;
    bore.solid = corner_4.solid;
    bore.x = 60 mm; bore.y = 40 mm; bore.z = 10 mm;
    bore.diameter = 30 mm; bore.depth = 12 mm;
  }
}

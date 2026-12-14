MT HO_09 {
  descriptor { version "0.1"; usage Instance; }
  naturalLanguage { summary "A held-out practice part for the step agent (docs/harness/20)."; }
  methodSignature {
    output Solid solid source algorithm.hole_6.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Points.PointXYZ p1; p1.x = 0 mm; p1.y = 0 mm; p1.z = 0 mm;
    module Geometry.Solids.Box plate;
    plate.corner = p1.point; plate.sizeX = 150 mm; plate.sizeY = 40 mm; plate.sizeZ = 8 mm;
    module Geometry.Operations.HoleSolid hole_1;
    hole_1.solid = plate.solid;
    hole_1.x = 15 mm; hole_1.y = 20 mm; hole_1.z = 8 mm;
    hole_1.diameter = 10 mm; hole_1.depth = 10 mm;
    module Geometry.Operations.HoleSolid hole_2;
    hole_2.solid = hole_1.solid;
    hole_2.x = 39 mm; hole_2.y = 20 mm; hole_2.z = 8 mm;
    hole_2.diameter = 10 mm; hole_2.depth = 10 mm;
    module Geometry.Operations.HoleSolid hole_3;
    hole_3.solid = hole_2.solid;
    hole_3.x = 63 mm; hole_3.y = 20 mm; hole_3.z = 8 mm;
    hole_3.diameter = 10 mm; hole_3.depth = 10 mm;
    module Geometry.Operations.HoleSolid hole_4;
    hole_4.solid = hole_3.solid;
    hole_4.x = 87 mm; hole_4.y = 20 mm; hole_4.z = 8 mm;
    hole_4.diameter = 10 mm; hole_4.depth = 10 mm;
    module Geometry.Operations.HoleSolid hole_5;
    hole_5.solid = hole_4.solid;
    hole_5.x = 111 mm; hole_5.y = 20 mm; hole_5.z = 8 mm;
    hole_5.diameter = 10 mm; hole_5.depth = 10 mm;
    module Geometry.Operations.HoleSolid hole_6;
    hole_6.solid = hole_5.solid;
    hole_6.x = 135 mm; hole_6.y = 20 mm; hole_6.z = 8 mm;
    hole_6.diameter = 10 mm; hole_6.depth = 10 mm;
  }
}

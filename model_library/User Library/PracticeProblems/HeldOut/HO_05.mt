MT HO_05 {
  descriptor { version "0.1"; usage Instance; }
  naturalLanguage { summary "A held-out practice part for the step agent (docs/harness/19)."; }
  methodSignature {
    output Solid solid source algorithm.baseHole_2.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Points.PointXYZ p1;
    p1.x = 0 mm; p1.y = 0 mm; p1.z = 0 mm;
    module Geometry.Solids.Box base;
    base.corner = p1.point;
    base.sizeX = 90 mm; base.sizeY = 40 mm; base.sizeZ = 10 mm;
    module Geometry.Points.PointXYZ p2;
    p2.x = 40 mm; p2.y = 0 mm; p2.z = 10 mm;
    module Geometry.Solids.Box rib;
    rib.corner = p2.point;
    rib.sizeX = 10 mm; rib.sizeY = 40 mm; rib.sizeZ = 50 mm;
    rib.operation = "join";
    rib.targets = [base.solid];
    module Geometry.Points.PointXYZ p3;
    p3.x = 39 mm; p3.y = 20 mm; p3.z = 45 mm;
    module Geometry.Solids.CylinderAt ribHole;
    ribHole.base = p3.point;
    ribHole.direction = "X";
    ribHole.height = 12 mm; ribHole.radius = 6.0 mm;
    ribHole.operation = "cut";
    ribHole.targets = [rib.solid];
    module Geometry.Operations.HoleSolid baseHole_1;
    baseHole_1.solid = ribHole.solid;
    baseHole_1.x = 15 mm; baseHole_1.y = 20 mm; baseHole_1.z = 10 mm;
    baseHole_1.diameter = 8 mm; baseHole_1.depth = 12 mm;
    module Geometry.Operations.HoleSolid baseHole_2;
    baseHole_2.solid = baseHole_1.solid;
    baseHole_2.x = 75 mm; baseHole_2.y = 20 mm; baseHole_2.z = 10 mm;
    baseHole_2.diameter = 8 mm; baseHole_2.depth = 12 mm;
  }
}

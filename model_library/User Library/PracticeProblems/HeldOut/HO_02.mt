MT HO_02 {
  descriptor { version "0.1"; usage Instance; }
  naturalLanguage { summary "A held-out practice part for the step agent (docs/harness/19)."; }
  methodSignature {
    output Solid solid source algorithm.wallHole.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Points.PointXYZ p1;
    p1.x = 0 mm; p1.y = 0 mm; p1.z = 0 mm;
    module Geometry.Solids.Box base;
    base.corner = p1.point;
    base.sizeX = 80 mm; base.sizeY = 50 mm; base.sizeZ = 8 mm;
    module Geometry.Points.PointXYZ p2;
    p2.x = 0 mm; p2.y = 0 mm; p2.z = 8 mm;
    module Geometry.Solids.Box upright;
    upright.corner = p2.point;
    upright.sizeX = 8 mm; upright.sizeY = 50 mm; upright.sizeZ = 52 mm;
    upright.operation = "join";
    upright.targets = [base.solid];
    module Geometry.Operations.HoleSolid baseHole_1;
    baseHole_1.solid = upright.solid;
    baseHole_1.x = 50 mm; baseHole_1.y = 15 mm; baseHole_1.z = 8 mm;
    baseHole_1.diameter = 8 mm; baseHole_1.depth = 10 mm;
    module Geometry.Operations.HoleSolid baseHole_2;
    baseHole_2.solid = baseHole_1.solid;
    baseHole_2.x = 50 mm; baseHole_2.y = 35 mm; baseHole_2.z = 8 mm;
    baseHole_2.diameter = 8 mm; baseHole_2.depth = 10 mm;
    module Geometry.Points.PointXYZ p3;
    p3.x = -1 mm; p3.y = 25 mm; p3.z = 40 mm;
    module Geometry.Solids.CylinderAt wallHole;
    wallHole.base = p3.point;
    wallHole.direction = "X";
    wallHole.height = 10 mm; wallHole.radius = 5.0 mm;
    wallHole.operation = "cut";
    wallHole.targets = [baseHole_2.solid];
  }
}

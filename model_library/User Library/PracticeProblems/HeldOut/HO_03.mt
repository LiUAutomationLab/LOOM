MT HO_03 {
  descriptor { version "0.1"; usage Instance; }
  naturalLanguage { summary "A held-out practice part for the step agent (docs/harness/19)."; }
  methodSignature {
    output Solid solid source algorithm.crossHole.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Points.PointXYZ p1;
    p1.x = 0 mm; p1.y = 0 mm; p1.z = 0 mm;
    module Geometry.Solids.CylinderAt shaft;
    shaft.base = p1.point;
    shaft.direction = "X";
    shaft.height = 100 mm; shaft.radius = 10.0 mm;
    module Geometry.Points.PointXYZ p2;
    p2.x = 40 mm; p2.y = 0 mm; p2.z = 0 mm;
    module Geometry.Solids.CylinderAt collar;
    collar.base = p2.point;
    collar.direction = "X";
    collar.height = 10 mm; collar.radius = 18.0 mm;
    collar.operation = "join";
    collar.targets = [shaft.solid];
    module Geometry.Points.PointXYZ p3;
    p3.x = 85 mm; p3.y = 0 mm; p3.z = -11 mm;
    module Geometry.Solids.CylinderAt crossHole;
    crossHole.base = p3.point;
    crossHole.direction = "Z";
    crossHole.height = 22 mm; crossHole.radius = 3.0 mm;
    crossHole.operation = "cut";
    crossHole.targets = [collar.solid];
  }
}

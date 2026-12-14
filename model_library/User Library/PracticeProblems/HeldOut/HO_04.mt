MT HO_04 {
  descriptor { version "0.1"; usage Instance; }
  naturalLanguage { summary "A held-out practice part for the step agent (docs/harness/19)."; }
  methodSignature {
    output Solid solid source algorithm.sideHole_2.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Points.PointXYZ p1;
    p1.x = 0 mm; p1.y = 0 mm; p1.z = 0 mm;
    module Geometry.Solids.Box block;
    block.corner = p1.point;
    block.sizeX = 100 mm; block.sizeY = 60 mm; block.sizeZ = 30 mm;
    module Geometry.Points.PointXYZ p2;
    p2.x = 20 mm; p2.y = 15 mm; p2.z = 18 mm;
    module Geometry.Solids.Box pocket;
    pocket.corner = p2.point;
    pocket.sizeX = 60 mm; pocket.sizeY = 30 mm; pocket.sizeZ = 13 mm;
    pocket.operation = "cut";
    pocket.targets = [block.solid];
    module Geometry.Points.PointXYZ p3;
    p3.x = 10 mm; p3.y = -1 mm; p3.z = 15 mm;
    module Geometry.Solids.CylinderAt sideHole_1;
    sideHole_1.base = p3.point;
    sideHole_1.direction = "Y";
    sideHole_1.height = 62 mm; sideHole_1.radius = 3.0 mm;
    sideHole_1.operation = "cut";
    sideHole_1.targets = [pocket.solid];
    module Geometry.Points.PointXYZ p4;
    p4.x = 90 mm; p4.y = -1 mm; p4.z = 15 mm;
    module Geometry.Solids.CylinderAt sideHole_2;
    sideHole_2.base = p4.point;
    sideHole_2.direction = "Y";
    sideHole_2.height = 62 mm; sideHole_2.radius = 3.0 mm;
    sideHole_2.operation = "cut";
    sideHole_2.targets = [sideHole_1.solid];
  }
}

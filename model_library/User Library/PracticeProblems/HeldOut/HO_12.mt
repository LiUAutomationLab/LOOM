MT HO_12 {
  descriptor { version "0.1"; usage Instance; }
  naturalLanguage { summary "A held-out practice part for the step agent (docs/harness/20)."; }
  methodSignature {
    output Solid solid source algorithm.hole_2.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Points.PointXYZ p1; p1.x = 0 mm; p1.y = 0 mm; p1.z = 0 mm;
    module Geometry.Solids.Box base;
    base.corner = p1.point; base.sizeX = 100 mm; base.sizeY = 60 mm; base.sizeZ = 8 mm;
    module Geometry.Points.PointXYZ p2; p2.x = 46 mm; p2.y = 0 mm; p2.z = 8 mm;
    module Geometry.Solids.Box upright;
    upright.corner = p2.point; upright.sizeX = 8 mm; upright.sizeY = 60 mm; upright.sizeZ = 50 mm;
    module Geometry.Boolean.BooleanUnion welded;
    welded.target = base.solid; welded.tool = upright.solid;
    module Geometry.Operations.HoleSolid hole_1;
    hole_1.solid = welded.solid;
    hole_1.x = 20 mm; hole_1.y = 30 mm; hole_1.z = 8 mm;
    hole_1.diameter = 10 mm; hole_1.depth = 10 mm;
    module Geometry.Operations.HoleSolid hole_2;
    hole_2.solid = hole_1.solid;
    hole_2.x = 80 mm; hole_2.y = 30 mm; hole_2.z = 8 mm;
    hole_2.diameter = 10 mm; hole_2.depth = 10 mm;
  }
}

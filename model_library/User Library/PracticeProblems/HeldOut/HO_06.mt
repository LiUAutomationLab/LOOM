MT HO_06 {
  descriptor { version "0.1"; usage Instance; }
  naturalLanguage { summary "A held-out practice part for the step agent (docs/harness/19)."; }
  methodSignature {
    output Solid solid source algorithm.bolt_6.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Points.PointXYZ p1;
    p1.x = 0 mm; p1.y = 0 mm; p1.z = 0 mm;
    module Geometry.Solids.CylinderAt disc;
    disc.base = p1.point;
    disc.direction = "Z";
    disc.height = 15 mm; disc.radius = 30.0 mm;
    module Geometry.Operations.HoleSolid bore;
    bore.solid = disc.solid;
    bore.x = 0 mm; bore.y = 0 mm; bore.z = 15 mm;
    bore.diameter = 25 mm; bore.depth = 17 mm;
    module Geometry.Operations.HoleSolid bolt_1;
    bolt_1.solid = bore.solid;
    bolt_1.x = 22.0 mm; bolt_1.y = 0.0 mm; bolt_1.z = 15 mm;
    bolt_1.diameter = 6 mm; bolt_1.depth = 17 mm;
    module Geometry.Operations.HoleSolid bolt_2;
    bolt_2.solid = bolt_1.solid;
    bolt_2.x = 11.0 mm; bolt_2.y = 19.052559 mm; bolt_2.z = 15 mm;
    bolt_2.diameter = 6 mm; bolt_2.depth = 17 mm;
    module Geometry.Operations.HoleSolid bolt_3;
    bolt_3.solid = bolt_2.solid;
    bolt_3.x = -11.0 mm; bolt_3.y = 19.052559 mm; bolt_3.z = 15 mm;
    bolt_3.diameter = 6 mm; bolt_3.depth = 17 mm;
    module Geometry.Operations.HoleSolid bolt_4;
    bolt_4.solid = bolt_3.solid;
    bolt_4.x = -22.0 mm; bolt_4.y = 0.0 mm; bolt_4.z = 15 mm;
    bolt_4.diameter = 6 mm; bolt_4.depth = 17 mm;
    module Geometry.Operations.HoleSolid bolt_5;
    bolt_5.solid = bolt_4.solid;
    bolt_5.x = -11.0 mm; bolt_5.y = -19.052559 mm; bolt_5.z = 15 mm;
    bolt_5.diameter = 6 mm; bolt_5.depth = 17 mm;
    module Geometry.Operations.HoleSolid bolt_6;
    bolt_6.solid = bolt_5.solid;
    bolt_6.x = 11.0 mm; bolt_6.y = -19.052559 mm; bolt_6.z = 15 mm;
    bolt_6.diameter = 6 mm; bolt_6.depth = 17 mm;
  }
}

MT HO_07 {
  descriptor { version "0.1"; usage Instance; }
  naturalLanguage { summary "A held-out practice part for the step agent (docs/harness/20)."; }
  methodSignature {
    output Solid solid source algorithm.hole_2.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Planes.StandardPlane ground; ground.orientation = "XY";
    module Geometry.Points.PointXYZ a; a.x = 0 mm; a.y = 0 mm; a.z = 0 mm;
    module Geometry.Points.PointXYZ b; b.x = 60 mm; b.y = 0 mm; b.z = 0 mm;
    module Geometry.Points.PointXYZ c; c.x = 60 mm; c.y = 40 mm; c.z = 0 mm;
    module Geometry.Points.PointXYZ d; d.x = 0 mm; d.y = 40 mm; d.z = 0 mm;
    module Geometry.Profiles.ClosedPolygonProfile outline; outline.points = [a.point, b.point, c.point, d.point];
    module Geometry.SheetMetal.BaseFlange base;
    base.profile = outline.profile;
    base.plane = ground.plane;
    base.thickness = 2 mm;
    base.bendRadius = 2 mm;
    module Geometry.Points.PointXYZ edge; edge.x = 60 mm; edge.y = 20 mm; edge.z = 2 mm;
    module Geometry.SheetMetal.EdgeFlange wall;
    wall.sheet = base.solid;
    wall.at = [edge.point];
    wall.length = 30 mm;
    module Geometry.Operations.HoleSolid hole_1;
    hole_1.solid = wall.solid;
    hole_1.x = 20 mm; hole_1.y = 12 mm; hole_1.z = 2 mm;
    hole_1.diameter = 6 mm; hole_1.depth = 4 mm;
    module Geometry.Operations.HoleSolid hole_2;
    hole_2.solid = hole_1.solid;
    hole_2.x = 20 mm; hole_2.y = 28 mm; hole_2.z = 2 mm;
    hole_2.diameter = 6 mm; hole_2.depth = 4 mm;
  }
}

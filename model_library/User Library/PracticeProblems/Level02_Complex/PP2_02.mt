MT PP2_02 {
  descriptor { usage Template; }
  naturalLanguage { summary "Complex tier 2.2 (create bench, docs/harness/17): a sheet-metal channel. A 2 mm sheet, inside bend radius 2 mm: a flat base 120 x 80 mm with a 25 mm flange bent up at 90 degrees along each 120 mm edge, and four 6 mm holes through the base, 20 mm in from each end and 20 mm in from each long edge."; }
  methodSignature {
    output Solid solid source algorithm.hole_4.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Planes.StandardPlane ground;
    ground.orientation = "XY";
    module Geometry.Points.PointXYZ a;
    a.x = 0 mm;
    a.y = 0 mm;
    a.z = 0 mm;
    module Geometry.Points.PointXYZ b;
    b.x = 120 mm;
    b.y = 0 mm;
    b.z = 0 mm;
    module Geometry.Points.PointXYZ c;
    c.x = 120 mm;
    c.y = 80 mm;
    c.z = 0 mm;
    module Geometry.Points.PointXYZ d;
    d.x = 0 mm;
    d.y = 80 mm;
    d.z = 0 mm;
    module Geometry.Profiles.ClosedPolygonProfile outline;
    outline.points = [a.point, b.point, c.point, d.point];
    module Geometry.SheetMetal.BaseFlange base;
    base.profile = outline.profile;
    base.plane = ground.plane;
    base.thickness = 2 mm;
    base.bendRadius = 2 mm;
    base.kFactor = 0.44;
    module Geometry.Points.PointXYZ frontEdge;
    frontEdge.x = 60 mm;
    frontEdge.y = 0 mm;
    frontEdge.z = 2 mm;
    module Geometry.Points.PointXYZ backEdge;
    backEdge.x = 60 mm;
    backEdge.y = 80 mm;
    backEdge.z = 2 mm;
    module Geometry.SheetMetal.EdgeFlange walls;
    walls.sheet = base.solid;
    walls.at = [frontEdge.point, backEdge.point];
    walls.length = 25 mm;
    walls.angle = 90 deg;
    module Geometry.Operations.HoleSolid hole_1;
    hole_1.solid = walls.solid;
    hole_1.x = 20 mm;
    hole_1.y = 20 mm;
    hole_1.z = 2 mm;
    hole_1.diameter = 6 mm;
    hole_1.depth = 6 mm;
    module Geometry.Operations.HoleSolid hole_2;
    hole_2.solid = hole_1.solid;
    hole_2.x = 100 mm;
    hole_2.y = 20 mm;
    hole_2.z = 2 mm;
    hole_2.diameter = 6 mm;
    hole_2.depth = 6 mm;
    module Geometry.Operations.HoleSolid hole_3;
    hole_3.solid = hole_2.solid;
    hole_3.x = 20 mm;
    hole_3.y = 60 mm;
    hole_3.z = 2 mm;
    hole_3.diameter = 6 mm;
    hole_3.depth = 6 mm;
    module Geometry.Operations.HoleSolid hole_4;
    hole_4.solid = hole_3.solid;
    hole_4.x = 100 mm;
    hole_4.y = 60 mm;
    hole_4.z = 2 mm;
    hole_4.diameter = 6 mm;
    hole_4.depth = 6 mm;
  }
}

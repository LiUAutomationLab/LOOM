MT PP2_03 {
  descriptor { usage Template; }
  naturalLanguage { summary "Complex tier 2.3 (create bench, docs/harness/17): a stringer-like Z section in 1.6 mm sheet, inside bend radius 2 mm. A web 300 x 40 mm lying flat, a 20 mm flange bent up along one long edge and a 20 mm flange bent down along the other, a jog at one end of the web (the end steps up by a 4 mm flat and runs on flat for 20 mm), and three 16 mm lightening holes along the middle of the web, 75 mm apart."; }
  methodSignature {
    output Solid solid source algorithm.lighten_3.solid;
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
    b.x = 300 mm;
    b.y = 0 mm;
    b.z = 0 mm;
    module Geometry.Points.PointXYZ c;
    c.x = 300 mm;
    c.y = 40 mm;
    c.z = 0 mm;
    module Geometry.Points.PointXYZ d;
    d.x = 0 mm;
    d.y = 40 mm;
    d.z = 0 mm;
    module Geometry.Profiles.ClosedPolygonProfile outline;
    outline.points = [a.point, b.point, c.point, d.point];
    module Geometry.SheetMetal.BaseFlange web;
    web.profile = outline.profile;
    web.plane = ground.plane;
    web.thickness = 1.6 mm;
    web.bendRadius = 2 mm;
    web.kFactor = 0.44;
    module Geometry.Points.PointXYZ endEdge;
    endEdge.x = 300 mm;
    endEdge.y = 20 mm;
    endEdge.z = 1.6 mm;
    module Geometry.SheetMetal.Jog endJog;
    endJog.sheet = web.solid;
    endJog.at = [endEdge.point];
    endJog.height = 4 mm;
    endJog.length = 20 mm;
    endJog.startInset = 0 mm;
    endJog.endInset = 0 mm;
    module Geometry.Points.PointXYZ upperEdge;
    upperEdge.x = 150 mm;
    upperEdge.y = 0 mm;
    upperEdge.z = 1.6 mm;
    module Geometry.SheetMetal.EdgeFlange upFlange;
    upFlange.sheet = endJog.solid;
    upFlange.at = [upperEdge.point];
    upFlange.length = 20 mm;
    upFlange.angle = 90 deg;
    module Geometry.Points.PointXYZ lowerEdge;
    lowerEdge.x = 150 mm;
    lowerEdge.y = 40 mm;
    lowerEdge.z = 0 mm;
    module Geometry.SheetMetal.EdgeFlange downFlange;
    downFlange.sheet = upFlange.solid;
    downFlange.at = [lowerEdge.point];
    downFlange.length = 20 mm;
    downFlange.angle = 90 deg;
    module Geometry.Operations.HoleSolid lighten_1;
    lighten_1.solid = downFlange.solid;
    lighten_1.x = 75 mm;
    lighten_1.y = 20 mm;
    lighten_1.z = 1.6 mm;
    lighten_1.diameter = 16 mm;
    lighten_1.depth = 5 mm;
    module Geometry.Operations.HoleSolid lighten_2;
    lighten_2.solid = lighten_1.solid;
    lighten_2.x = 150 mm;
    lighten_2.y = 20 mm;
    lighten_2.z = 1.6 mm;
    lighten_2.diameter = 16 mm;
    lighten_2.depth = 5 mm;
    module Geometry.Operations.HoleSolid lighten_3;
    lighten_3.solid = lighten_2.solid;
    lighten_3.x = 225 mm;
    lighten_3.y = 20 mm;
    lighten_3.z = 1.6 mm;
    lighten_3.diameter = 16 mm;
    lighten_3.depth = 5 mm;
  }
}

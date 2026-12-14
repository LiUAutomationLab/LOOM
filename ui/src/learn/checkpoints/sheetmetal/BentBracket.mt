MT BentBracket {
  descriptor { usage Template; }
  naturalLanguage { summary "A steel plate with one edge bent up 90 degrees into a flange, and an M6 hole through the flange."; }
  methodSignature {
    value Length thickness source configuration.thickness;
    value Length flangeLength source configuration.flangeLength;
    output Solid bracket source algorithm.hole.solid;
  }
  configuration {
    parameter Length thickness domain [1 mm,6 mm] default 2 mm;
    parameter Length flangeLength domain [12 mm,50 mm] default 20 mm;
  }
  algorithm {
    module Geometry.Points.PointXYZ a;
    a.x = 0 m;
    a.y = 0 m;
    a.z = 0 m;
    module Geometry.Points.PointXYZ b;
    b.x = 100 mm;
    b.y = 0 m;
    b.z = 0 m;
    module Geometry.Points.PointXYZ c;
    c.x = 100 mm;
    c.y = 60 mm;
    c.z = 0 m;
    module Geometry.Points.PointXYZ d;
    d.x = 0 m;
    d.y = 60 mm;
    d.z = 0 m;
    module Geometry.Profiles.ClosedPolygonProfile outline;
    outline.points = [a.point, b.point, c.point, d.point];
    module Geometry.Planes.StandardPlane flat;
    flat.orientation = "XY";
    module Geometry.SheetMetal.BaseFlange sheet;
    sheet.profile = outline.profile;
    sheet.plane = flat.plane;
    sheet.thickness = inputs.thickness;
    sheet.bendRadius = inputs.thickness;
    module Geometry.Points.PointXYZ edge;
    edge.x = 100 mm;
    edge.y = 30 mm;
    edge.z = inputs.thickness;
    module Geometry.SheetMetal.EdgeFlange wing;
    wing.sheet = sheet.solid;
    wing.at = [edge.point];
    wing.length = inputs.flangeLength;
    module Geometry.Points.PointXYZ holeAt;
    holeAt.x = 100 mm + 2 * inputs.thickness;
    holeAt.y = 30 mm;
    holeAt.z = 3 * inputs.thickness + 8 mm;
    module Geometry.Hardware.HoleWizard hole;
    hole.solid = wing.solid;
    hole.at = holeAt.point;
    hole.size = "M6";
  }
}

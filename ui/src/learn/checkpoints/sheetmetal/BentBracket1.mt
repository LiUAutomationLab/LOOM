MT BentBracket {
  descriptor { usage Template; }
  naturalLanguage { summary "A flat steel plate, 100 by 60 millimetres, as a sheet-metal base flange."; }
  methodSignature {
    value Length thickness source configuration.thickness;
    output Solid plate source algorithm.sheet.solid;
  }
  configuration {
    parameter Length thickness domain [1 mm,6 mm] default 2 mm;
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
  }
}

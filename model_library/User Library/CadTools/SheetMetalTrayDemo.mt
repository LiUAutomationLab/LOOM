MT SheetMetalTrayDemo {
  descriptor { version "0.1"; usage Instance; }
  naturalLanguage { summary "Sheet-metal tray: a base flange (the sheet rules: thickness, bend radius, K-factor) with an upright edge flange on each of its four edges, a hole drilled through the base, and its flat pattern laid beside it. Each flange edge is named by a point that follows the parameters, so the tray resizes without redrawing. Sheet Metal > Export flat pattern downloads the flat pattern; Bend table lists the four bends."; }
  methodSignature {
    values configuration;
    output Solid tray source algorithm.tray.solid;
    output Solid blank source algorithm.blank.solid;
  }
  configuration {
    parameter Length length domain [0.02 m,1 m] default 0.12 m;
    parameter Length depth domain [0.02 m,1 m] default 0.08 m;
    parameter Length height domain [0.005 m,0.5 m] default 0.025 m;
    parameter Length thickness domain [0.0005 m,0.01 m] default 0.0015 m;
    parameter Length bendRadius domain [0.0005 m,0.05 m] default 0.002 m;
    parameter Length holeDiameter domain [0.001 m,0.05 m] default 0.012 m;
  }
  algorithm {
    module Geometry.Planes.StandardPlane ground; ground.orientation = "XY";
    module Geometry.Points.PointXYZ a;
    a.x = 0 m;
    a.y = 0 m;
    a.z = 0 m;
    module Geometry.Points.PointXYZ b;
    b.x = inputs.length;
    b.y = 0 m;
    b.z = 0 m;
    module Geometry.Points.PointXYZ c;
    c.x = inputs.length;
    c.y = inputs.depth;
    c.z = 0 m;
    module Geometry.Points.PointXYZ d;
    d.x = 0 m;
    d.y = inputs.depth;
    d.z = 0 m;
    module Geometry.Profiles.ClosedPolygonProfile outline; outline.points = [a.point, b.point, c.point, d.point];
    module Geometry.SheetMetal.BaseFlange base;
    base.profile = outline.profile;
    base.plane = ground.plane;
    base.thickness = inputs.thickness;
    base.bendRadius = inputs.bendRadius;
    base.kFactor = 0.44;
    module Geometry.Points.PointXYZ rightEdge;
    rightEdge.x = inputs.length;
    rightEdge.y = inputs.depth / 2;
    rightEdge.z = inputs.thickness;
    module Geometry.Points.PointXYZ leftEdge;
    leftEdge.x = 0 m;
    leftEdge.y = inputs.depth / 2;
    leftEdge.z = inputs.thickness;
    module Geometry.Points.PointXYZ frontEdge;
    frontEdge.x = inputs.length / 2;
    frontEdge.y = 0 m;
    frontEdge.z = inputs.thickness;
    module Geometry.Points.PointXYZ backEdge;
    backEdge.x = inputs.length / 2;
    backEdge.y = inputs.depth;
    backEdge.z = inputs.thickness;
    module Geometry.SheetMetal.EdgeFlange walls;
    walls.sheet = base.solid;
    walls.at = [rightEdge.point, leftEdge.point, frontEdge.point, backEdge.point];
    walls.length = inputs.height;
    module Geometry.Operations.HoleSolid tray;
    tray.solid = walls.solid;
    tray.x = inputs.length / 2;
    tray.y = inputs.depth / 2;
    tray.z = inputs.thickness;
    tray.diameter = inputs.holeDiameter;
    tray.depth = inputs.thickness * 3;
    module Geometry.SheetMetal.FlatPattern flat; flat.sheet = tray.solid;
    module Geometry.Operations.TranslateSolid blank;
    blank.solid = flat.solid;
    blank.dx = inputs.length + inputs.height * 2 + 0.06 m;
    blank.dy = 0 m;
    blank.dz = 0 m;
  }
}

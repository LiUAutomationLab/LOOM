MT SheetMetalBracketDemo {
  descriptor { version "0.1"; usage Instance; }
  naturalLanguage { summary "Sheet-metal bracket: a base leg and an upright flange joined by a true bend (SheetMetalFlange), with a mounting hole drilled through the base (HoleSolid). Thickness, bend radius, leg lengths and width are parameters, so the part resizes without redrawing."; }
  methodSignature {
    values configuration;
    output Solid solid source algorithm.bracket.solid;
  }
  configuration {
    parameter Length thickness domain [0.0005 m,0.01 m] default 0.002 m;
    parameter Length bendRadius domain [0.0005 m,0.05 m] default 0.002 m;
    parameter Length baseLength domain [0.01 m,1 m] default 0.06 m;
    parameter Length flangeHeight domain [0.01 m,1 m] default 0.04 m;
    parameter Length width domain [0.01 m,1 m] default 0.05 m;
    parameter Length holeDiameter domain [0.001 m,0.05 m] default 0.008 m;
  }
  algorithm {
    module Geometry.Points.PointXYZ origin;
    origin.x = 0 m;
    origin.y = 0 m;
    origin.z = 0 m;
    module Geometry.SheetMetal.SheetMetalFlange flange;
    flange.origin = origin.point;
    flange.thickness = inputs.thickness;
    flange.bendRadius = inputs.bendRadius;
    flange.baseLength = inputs.baseLength;
    flange.flangeHeight = inputs.flangeHeight;
    flange.width = inputs.width;
    module Geometry.Operations.HoleSolid bracket;
    bracket.solid = flange.solid;
    bracket.x = inputs.baseLength / 3;
    bracket.y = inputs.width / 2;
    bracket.z = inputs.thickness;
    bracket.diameter = inputs.holeDiameter;
    bracket.depth = inputs.thickness * 3;
  }
}

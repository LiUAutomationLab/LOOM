MT SheetMetalBracket {
  // SHEET METAL, the smallest case. A part of the controller stand: the bend's outside corner is on the origin; the base leg along x, the width along y, z up.
  descriptor { role Part; version "0.1"; usage Template; }

  about { summary "A sheet-metal angle: a base leg and an upright flange joined by one true bend, with two holes in the base. Two of them guide the tray on the stand's rails. Thickness, bend radius, legs and width are parameters, so it resizes without redrawing. Its detail drawing is Documents/Drawings/SheetMetalBracketDrawing.mt."; }

  outputs {
    output Solid solid source steps.bracket.solid;
    output Point corner source steps.origin.point;
  }

  parameters {
    parameter Length thickness domain [0.0005 m,0.01 m] default 0.002 m;
    parameter Length bendRadius domain [0.0005 m,0.02 m] default 0.002 m;
    parameter Length baseLength domain [0.015 m,0.2 m] default 0.02 m;
    parameter Length flangeHeight domain [0.01 m,0.2 m] default 0.022 m;
    parameter Length width domain [0.03 m,1 m] default 0.18 m;
    parameter Length holeSpacing domain [0.01 m,0.9 m] default 0.14 m;
    parameter Length holeInset domain [0.005 m,0.1 m] default 0.012 m;
  }

  steps {
    module Geometry.Points.PointXYZ origin;
    origin.x = 0 m; origin.y = 0 m; origin.z = 0 m;
    module Geometry.SheetMetal.SheetMetalFlange flange;
    flange.origin = origin.point; flange.thickness = inputs.thickness; flange.bendRadius = inputs.bendRadius;
    flange.baseLength = inputs.baseLength; flange.flangeHeight = inputs.flangeHeight; flange.width = inputs.width;
    let List<Point> spots = [];
    for each s in [-1, 1] {
      module Geometry.Points.PointXYZ spot;
      spot.x = inputs.holeInset; spot.y = inputs.width / 2 + s * inputs.holeSpacing / 2; spot.z = inputs.thickness;
      append spot.point to spots;
    }
    module Geometry.Hardware.IsoHoleSeries holes;
    holes.solid = flange.solid; holes.at = spots; holes.size = "M5";
    module Geometry.Operations.AssignMaterial bracket;
    bracket.solid = holes.solid; bracket.material = "Steel"; bracket.colour = "#8d99a6";

  }
}

MT MiterFlange {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "Sheet-metal miter flange: Edge flange with closed corners. Pick the edges of a chain (the sides of a tray, one point on each); each gets a bend and a flange of the same length and angle, and where two picked edges meet at a corner their flanges run into the corner and are mitred on the plane between them, leaving cornerGap, ready to weld or to leave as a seam. The flat pattern cuts the bend zones to match. Insets, reliefs, the bend radius and bendTable work as in Edge flange. kFactor, when given, is this feature's own K-factor for its bends, in place of the part's bend method."; useWhen "Use it to add a flange to a sheet edge where the corners are closed, unlike EdgeFlange which leaves them open."; }
  methodSignature {
    values configuration;
    output Solid solid source algorithm.flanged.solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter List<Point> at required;
    parameter Length length domain [0.0001 m,100 m] default 0.02 m;
    parameter Angle angle domain [1 deg,180 deg] default 90 deg;
    parameter Length bendRadius domain [0 m,0.5 m] default 0 m;
    parameter Length cornerGap domain [0 m,0.01 m] default 0.0001 m;
    parameter Length startInset domain [0 m,100 m] default 0 m;
    parameter Length endInset domain [0 m,100 m] default 0 m;
    parameter String bendTable default "";
    parameter Real kFactor domain [0,1] optional;
  }
  algorithm {
    module Geometry.SheetMetal.EdgeFlange flanged;
    flanged.sheet = inputs.sheet;
    flanged.at = inputs.at;
    flanged.length = inputs.length;
    flanged.angle = inputs.angle;
    flanged.bendRadius = inputs.bendRadius;
    flanged.cornerGap = inputs.cornerGap;
    flanged.startInset = inputs.startInset;
    flanged.endInset = inputs.endInset;
    flanged.bendTable = inputs.bendTable;
    flanged.kFactor = inputs.kFactor;
    flanged.corner = "closed";
  }
}

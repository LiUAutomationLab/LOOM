MT BreakCorner {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal corner break: rounds (kind round, size is the radius) or chamfers (kind chamfer, size is the setback along each edge) the corners of the base flange in the sheet plane, as a laser or punch cuts them. Put a point at or near each corner to break. The corner is cut with Open CASCADE's exact 2D fillet, so it works for any corner angle and the flat pattern and DXF carry a true arc. Works on the base flange, before or after flanges are added."; useWhen "Use it to round or chamfer the corners of the base flange in the sheet plane."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter List<Point> at required;
    parameter Length size domain [0.00001 m,1 m] default 0.005 m;
    parameter String kind domain ["round", "chamfer"] default "round";
  }
  algorithm {
    operation sheetCorner;
  }
}

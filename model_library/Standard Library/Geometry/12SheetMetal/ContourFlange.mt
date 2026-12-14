MT ContourFlange {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal contour flange: a profile drawn square to a sheet edge (a sketch of lines, or a polyline: the flange's centre line) run off the edge nearest the point in at, the whole edge long, as chained flanges with the sheet's thickness and K-factor and a bend of bendRadius (0: the sheet's) at every corner, the edge included. The profile keeps its shape: its first point is the virtual sharp of the bend at the edge (the bend starts at the edge), each later corner the next bend's, the last point the flange tip; a segment must be longer than the set-backs of its bends. reverse runs the profile from its other end. Arcs in the profile are refused: draw corners, and the bends round them. Flat pattern, DXF and the bend table list every bend. Several points in at, one on each edge of a chain joined end to end (straight or curved), run the profile along the whole chain, mitred where the edges meet at an angle, as SolidWorks' Miter flange; startOffset and endOffset (optional) stop it that far short of the two ends of the chain. The profile is drawn square to the edge where the chain starts."; useWhen "Use it to add a flange with a custom profile shape along the entire edge nearest the point."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter List<Point> at required;
    parameter Curve profile required;
    parameter Length bendRadius domain [0 m,0.5 m] default 0 m;
    parameter Boolean reverse default false;
    parameter Length startOffset domain [0 m,10 m] optional;
    parameter Length endOffset domain [0 m,10 m] optional;
  }
  algorithm {
    operation sheetContourFlange;
  }
}

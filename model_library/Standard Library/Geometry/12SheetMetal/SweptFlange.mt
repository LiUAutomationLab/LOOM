MT SweptFlange {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal swept flange: a profile (a polyline of the flange centre line, drawn square to the edge where the curved sheet edge nearest the point in at was picked, first point on the sheet mid-plane at the edge) run along the sheet edges picked in at (one point on each edge, curved or straight, joined end to end into one path, as along the whole side of a part; startOffset and endOffset stop it that far short of the path's two ends, on a straight end edge) with a bend at every corner, mitred where the edges meet at an angle. For a single bend and a flat flange, Edge flange also runs along curved edges. The profile is carried along the edge with the face normal fixed, so the offset from the edge stays the same. The flat pattern lays the flange out as the blank it is formed from: the edge moved out by the developed length."; useWhen "Use it to add a flange whose centre line follows a curved path, unlike a straight edge flange."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter List<Point> at required;
    parameter Curve profile required;
    parameter Length bendRadius domain [0 m,0.5 m] default 0 m;
    parameter Length startOffset domain [0 m,10 m] default 0 m;
    parameter Length endOffset domain [0 m,10 m] default 0 m;
  }
  algorithm {
    operation sheetSweptFlange;
  }
}

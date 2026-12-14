MT Rip {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal rip: a slit of the given width cut through the base flange along a line, the way a fabricator opens a seam so a part can unfold. Click the edge to rip (at: a point on each straight edge of the base, as SolidWorks' Rip takes the edges), or give a line (path); the line is projected onto the base flange's plane. A clicked edge of a flat flange is ripped through that flange (an edge on a bend is refused); a line (path) rips the base only."; useWhen "Use it to cut a slit of a specific width along a line to open a seam for unfolding."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter List<Point> at default [];
    parameter Line path optional;
    parameter Length width domain [0.00001 m,0.1 m] default 0.0005 m;
  }
  algorithm {
    operation sheetRip;
  }
}

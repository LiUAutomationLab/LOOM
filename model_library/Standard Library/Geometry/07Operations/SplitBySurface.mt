MT SplitBySurface {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Split a solid with surfaces or with lines (Open CASCADE BRepAlgoAPI_Splitter): surfaces are any surfaces that reach right across the part (a filled, lofted, offset or extruded surface, a patch); paths are open lines (a sketch path, a polyline) swept both ways along the normal of plane right through the part, as a sketch line splits a body. solid is every piece kept together as one multi-body part; parts lists the pieces one by one (use them in Remove body, Move, Combine) and count says how many there are. To split with a flat plane use SplitSolid, with another solid VolumeSplitter. keepAt (a click on each piece to keep) keeps only those pieces in solid, parts and count; empty keeps every piece."; useWhen "Use it to cut a solid into multiple pieces with surfaces or lines that cross the entire part."; }
  methodSignature {
    value Solid solid source configuration.solid;
    value List<Surface> surfaces source configuration.surfaces;
    value List<Curve> paths source configuration.paths;
    value Plane plane source configuration.plane optional;
    value List<Point> keepAt source configuration.keepAt;
    output Solid solid;
    output List<Solid> parts;
    output Integer count;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Surface> surfaces default [];
    parameter List<Curve> paths default [];
    parameter Plane plane optional;
    parameter List<Point> keepAt default [];
  }
  algorithm {
    operation splitBySurfaces;
  }
}

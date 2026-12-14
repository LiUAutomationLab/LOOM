MT SurfaceIntersection {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "The exact line where a face of one solid meets a face of another (or the same) solid: atA and atB are points on the two faces. trim faces keeps the part inside both faces (the seam you see); trim surfaces intersects the whole surfaces behind them (Open CASCADE GeomAPI_IntSS), cut to the box round both solids: where the faces would meet if they ran on. length is the length of all of it and loops how many pieces."; useWhen "Use it to find the exact line where two specific faces meet, unlike IntersectionCurve which finds where entire solid skins cross."; }
  methodSignature {
    values configuration;
    output Curve curve;
    output Length length;
    output Integer loops;
  }
  configuration {
    parameter Solid solidA required;
    parameter List<Point> atA required;
    parameter Solid solidB required;
    parameter List<Point> atB required;
    parameter String trim domain ["faces", "surfaces"] default "faces";
  }
  algorithm {
    operation surfaceIntersection;
  }
}

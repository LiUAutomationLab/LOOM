MT MatchSurface {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Rebuilds a surface so its edge nearest the point near lies on the edge of the target surface nearest it, tangent (G1) or curvature continuous (G2) to the target: the gap and the kink between two panels are closed. The opposite edge stays where it is and the side edges bend to meet the new ends. targetAt matches onto several target edges end to end (each nearest a point, on any face of the target): the edge then runs from one free end of the chain to the other, tangent to every target face."; useWhen "Use it to close a gap and match the tangent or curvature of an existing surface to a target surface."; }
  methodSignature {
    values configuration;
    output Surface surface;
  }
  configuration {
    parameter Surface surface required;
    parameter Surface target required;
    parameter Point near required;
    parameter String continuity domain ["G1", "G2", "G3"] default "G1";
    parameter List<Point> targetAt default [];
  }
  algorithm {
    operation matchSurface;
  }
}

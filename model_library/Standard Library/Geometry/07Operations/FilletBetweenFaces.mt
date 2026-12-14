MT FilletBetweenFaces {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Face fillet: pick a point on each of two faces of one solid (atA, atB) and the edges they share are rounded with radius. Use it when it is easier to name the two faces than the edge between them. The faces must touch along an edge; for faces with a gap between them use Surface fillet (SurfaceFilletSolids), which rolls a ball between them."; useWhen "Use it to round the shared edges between two specific faces of a solid, rather than selecting individual edges."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> atA required;
    parameter List<Point> atB required;
    parameter Length radius domain [0.000001 m,100 m] default 5 mm;
  }
  algorithm {
    operation filletBetweenFaces;
  }
}

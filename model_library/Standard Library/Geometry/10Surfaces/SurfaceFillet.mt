MT SurfaceFillet {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A rolling-ball fillet of the given radius between a face of body A and a face of a separate body B that meets or crosses it. atA and atB are points on the two faces: they pick the faces and the side the ball rolls on (the ball sits in the corner between the part of A around atA and the part of B around atB). A body is a surface (surfaceA, surfaceB) or a solid taken by its skin (solidA, solidB). trim both: A and B are trimmed back to the fillet and sewn to it, one surface; first: only A is trimmed and sewn to the fillet, B is left as it is; none: the fillet strip alone. fillet is always the strip alone. Refused when the faces do not meet, or when the ball does not fit between them. For two solids joined into one solid use SurfaceFilletSolids."; useWhen "Use it to round the intersection of two separate surfaces; for solids, use SurfaceFilletSolids."; }
  methodSignature {
    value Surface surfaceA source configuration.surfaceA optional;
    value Solid solidA source configuration.solidA optional;
    value Point atA source configuration.atA;
    value Surface surfaceB source configuration.surfaceB optional;
    value Solid solidB source configuration.solidB optional;
    value Point atB source configuration.atB;
    value Length radius source configuration.radius;
    value String trim source configuration.trim;
    output Surface surface;
    output Surface fillet;
  }
  configuration {
    parameter Surface surfaceA optional;
    parameter Solid solidA optional;
    parameter Point atA required;
    parameter Surface surfaceB optional;
    parameter Solid solidB optional;
    parameter Point atB required;
    parameter Length radius default 5 mm;
    parameter String trim domain ["both", "first", "none"] default "both";
  }
  algorithm {
    operation surfaceFillet;
  }
}

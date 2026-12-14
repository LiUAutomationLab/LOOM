MT TrimByPlane {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native trim: keeps the part of a solid on one side of a plane and discards the rest. Keep above is the side the plane's normal points to, below the other side. Use it for half-models (symmetry), sections and cutting a part to length. If the plane misses the solid, the whole solid is kept on the side it lies on, and an error says nothing is left on the other. Use SplitSolid to keep both sides. keepAt, a click on the part on the side to keep, decides the side instead: the side of the plane the click lies on is kept, whichever way the normal points (keep is not read then)."; useWhen "Use it to keep only the part of a solid on one side of a plane, discarding the rest."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Plane plane required;
    parameter String keep domain ["above", "below"] default "above";
    parameter List<Point> keepAt default [];
  }
  algorithm {
    operation trimByPlane;
  }
}

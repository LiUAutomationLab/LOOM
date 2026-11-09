MT ClosedSurfaceSolid {
  descriptor { usage Template; implementation Primitive; }
  naturalLanguage { summary "Sew explicitly supplied native faces into exactly one closed shell, orient it and construct a valid positive-volume solid. Open boundaries, gaps, duplicate/non-manifold faces and disconnected shells are rejected. This operation does not invent missing caps or fuse separate solids."; }
  methodSignature {
    input List<Surface> surfaces source configuration.surfaces;
    input Length sewingTolerance source configuration.sewingTolerance;
    output Solid solid;
  }
  configuration {
    parameter List<Surface> surfaces required;
    parameter Length sewingTolerance domain [0.000000001 m, 0.001 m] default 0.0000001 m;
  }
  algorithm {
    operation closedSurfaceSolid;
    arguments { surfaces = inputs.surfaces; sewingTolerance = inputs.sewingTolerance; }
  }
}

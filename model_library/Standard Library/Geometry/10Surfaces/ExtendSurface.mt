MT ExtendSurface {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Grows a surface past its edge nearest each point of near (edges of the face the first point is nearest) by a length, carrying on smoothly (curvature continuous) in the direction the surface was going; with no point every edge is extended. A trimmed surface is taken out to its parameter box first. mode natural grows the surface on as it curves (curvature continuous, as before); tangent runs it straight on along the surface's direction at the edge. upTo is a plane each extension runs out to (length is then not used)."; useWhen "Use it to grow a surface past its edge by a length, continuing the existing curvature smoothly."; }
  methodSignature {
    value Surface surface source configuration.surface;
    value Length length source configuration.length;
    value List<Point> near source configuration.near;
    value String mode source configuration.mode;
    value Plane upTo source configuration.upTo optional;
    value Boolean extendNeighbours source configuration.extendNeighbours;
    output Surface surface;
  }
  configuration {
    parameter Surface surface required;
    parameter Length length domain [0.00001 m,10 m] default 10 mm;
    parameter List<Point> near default [];
    parameter String mode domain ["natural", "tangent"] default "natural";
    parameter Plane upTo optional;
    parameter Boolean extendNeighbours default false;
  }
  algorithm {
    operation extendSurface;
  }
}

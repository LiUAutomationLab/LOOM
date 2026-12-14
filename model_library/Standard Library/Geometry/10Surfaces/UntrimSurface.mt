MT UntrimSurface {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Gives back the whole surface a trimmed surface lies on: holes and trimmed corners are removed (a plane or a cylinder goes back to the box of its parameters, a spline surface to its own edges). fill holes fills the holes and keeps the outer boundary (only the holes nearest the points at, when given); fill outer takes the outer boundary away and keeps the holes."; useWhen "Use it when you have a trimmed surface and need the full underlying geometry, such as a complete cylinder or plane, for further operations."; }
  methodSignature {
    values configuration;
    output Surface surface;
  }
  configuration {
    parameter Surface surface required;
    parameter String fill domain ["everything", "holes", "outer"] default "everything";
    parameter List<Point> at default [];
  }
  algorithm {
    operation untrimSurface;
  }
}

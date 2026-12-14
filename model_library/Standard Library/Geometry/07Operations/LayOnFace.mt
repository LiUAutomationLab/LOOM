MT LayOnFace {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Turns a solid so a flat face you pick lies on the build plate (the XY plane) with the solid standing on it, the way a slicer lays a part on a face for printing. Pick the face with at; the part keeps its X and Y position under the picked point. Export it as STL or 3MF afterwards."; useWhen "Use it to rotate a solid so a specific flat face lies on the build plate for 3D printing."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at default [];
  }
  algorithm {
    operation layOnFace;
  }
}

MT PatternAtPoints {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Pattern at points, as the sketch-driven and table-driven patterns of other CAD programs: copies of solid moved so its base point lands on each of points, each turned about the axis nx, ny, nz through its point by its own angle in angles (one angle for all, or none). The points can come from a sketch, a table or any list of points. feature (the result of a cut, hole or boss) patterns the feature instead of copying a solid: it is made again at every point, moved from base (turned by its angle), on the feature's own body, which is solid (and the one item of solids); solid is not needed then. Without feature, solid (the output) is the first copy."; useWhen "Use it to place copies of a body at points that do not form a row or a ring, such as holes or bosses on a sketch, or a table of positions and angles."; }
  methodSignature {
    values configuration;
    output List<Solid> solids;
    output Solid solid;
  }
  configuration {
    parameter Solid solid optional;
    parameter List<Point> points required;
    parameter Point base optional;
    parameter List<Angle> angles default [];
    parameter Real nx default 0;
    parameter Real ny default 0;
    parameter Real nz default 1;
    parameter Solid feature optional;
  }
  algorithm {
    operation patternAtPoints;
  }
}

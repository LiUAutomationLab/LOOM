MT PlaneThroughAxisPoint {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "The plane that holds an axis (a line) and a point off it, with the axis start as its origin and its normal by the right-hand rule from the axis direction toward the point. A point on the axis is refused."; useWhen "Use it to define a plane containing a specific axis line and a point off that line."; }
  methodSignature {
    value Line axis source configuration.axis optional;
    value Point point source configuration.point;
    value Solid solid source configuration.solid optional;
    value List<Point> at source configuration.at;
    value String axisSource source configuration.axisSource;
    output Plane plane;
  }
  configuration {
    parameter Line axis optional;
    parameter Point point required;
    parameter Solid solid optional;
    parameter List<Point> at default [];
    parameter String axisSource domain ["line", "edge", "round face"] default "line";
  }
  algorithm {
    operation planeThroughAxisPoint;
  }
}

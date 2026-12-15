MT PlaneThroughAxisPoint {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "The plane that holds an axis (a line) and a point off it, with the axis start as its origin and its normal by the right-hand rule from the axis direction toward the point. A point on the axis is refused."; useWhen "Use it to define a plane containing a specific axis line and a point off that line."; }
  outputs {
    value Line axis source parameters.axis optional;
    value Point point source parameters.point;
    value Solid solid source parameters.solid optional;
    value List<Point> at source parameters.at;
    value String axisSource source parameters.axisSource;
    output Plane plane;
  }
  parameters {
    parameter Line axis optional;
    parameter Point point required;
    parameter Solid solid optional;
    parameter List<Point> at default [];
    parameter String axisSource domain ["line", "edge", "round face"] default "line";
  }
  steps {
    operation planeThroughAxisPoint;
  }
}

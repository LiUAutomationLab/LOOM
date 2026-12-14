MT PerpendicularPlane {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A plane square to a line or axis, through a point on it (or the plane of a hole or shaft picked on a body): for cross-sections and sketches along a path."; useWhen "Use it to create a cross-section plane square to a line or axis, passing through a specific point on that axis."; }
  methodSignature {
    value Line axis source configuration.axis optional;
    value Plane plane source configuration.plane optional;
    value Point point source configuration.point optional;
    value Solid axisSolid source configuration.axisSolid optional;
    value List<Point> axisAt source configuration.axisAt;
    output Plane plane;
  }
  configuration {
    parameter Line axis optional;
    parameter Plane plane optional;
    parameter Point point optional;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
  }
  algorithm {
    operation perpendicularPlane;
  }
}

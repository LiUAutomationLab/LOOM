MT PerpendicularPlane {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A plane square to a line or axis, through a point on it (or the plane of a hole or shaft picked on a body): for cross-sections and sketches along a path."; useWhen "Use it to create a cross-section plane square to a line or axis, passing through a specific point on that axis."; }
  outputs {
    value Line axis source parameters.axis optional;
    value Plane plane source parameters.plane optional;
    value Point point source parameters.point optional;
    value Solid axisSolid source parameters.axisSolid optional;
    value List<Point> axisAt source parameters.axisAt;
    output Plane plane;
  }
  parameters {
    parameter Line axis optional;
    parameter Plane plane optional;
    parameter Point point optional;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
  }
  steps {
    operation perpendicularPlane;
  }
}

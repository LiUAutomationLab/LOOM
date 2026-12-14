MT PlaneAlongPath {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "The plane square to a path (a curve: a polyline, an arc, a spline, a route) a distance along it (measure distance) or a fraction of its whole length (measure fraction, 0 at the start, 1 at the end), found by Open CASCADE GCPnts_AbscissaPoint. Its normal is the path direction there; point is where it crosses the path. Use it to place sweep sections, cuts and stations along a path."; useWhen "Use it to place a plane square to a curve at a specific distance or fraction along its length."; }
  methodSignature {
    values configuration;
    output Plane plane;
    output Point point;
  }
  configuration {
    parameter Curve path required;
    parameter String measure domain ["distance", "fraction"] default "distance";
    parameter Length distance domain [0 m,1000 m] default 0 m;
    parameter Real fraction domain [0,1] default 0.5;
  }
  algorithm {
    operation planeAlongPath;
  }
}

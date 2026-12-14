MT PointCloudSurface {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A smooth surface fitted through scattered measured points (at least four, not on one line): a thin plate on the best-fit plane of the points pulled through each one, bounded by the box they cover on that plane."; useWhen "Use it to create a smooth surface from scattered measured points that do not lie on a single line."; }
  methodSignature {
    values configuration;
    output Surface surface;
  }
  configuration {
    parameter List<Point> points required;
    parameter Length tolerance domain [0.000000001 m,0.01 m] default 0.01 mm;
  }
  algorithm {
    operation pointCloudSurface;
  }
}

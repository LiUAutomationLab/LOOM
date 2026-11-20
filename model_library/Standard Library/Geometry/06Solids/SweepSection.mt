MT SweepSection {
  descriptor { usage Template; implementation Primitive; }
  naturalLanguage { summary "Sweep a supplied closed planar section along ordered native spline or arc segments and return one checked solid."; }
  methodSignature {
    input List<SplineCurve> path source configuration.path;
    input List<Point> section source configuration.section;
    output Solid solid;
  }
  configuration {
    parameter List<SplineCurve> path required;
    parameter List<Point> section required;
  }
  algorithm {
    operation sweepSection;
    arguments { path = inputs.path; section = inputs.section; }
  }
}

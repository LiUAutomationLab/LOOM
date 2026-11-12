MT CurveThroughPointsConstructor {
  descriptor { role Interface; }
  naturalLanguage {
    summary "Construct one open curve through the supplied points in order, from the first point to the last.";
    concepts { Language.MethodInterface; Geometry.Curve; }
  }
  contract {
    interface Method curveThroughPoints {
      input List<Point> points;
      output Curve curve;
    }
  }
}

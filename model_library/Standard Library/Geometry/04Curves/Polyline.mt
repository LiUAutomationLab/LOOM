MT Polyline {
  descriptor {
    version "0.11"; usage Template;  implementation Primitive;
  }
  naturalLanguage { summary "Native ordered open polyline through MT-supplied points. Consecutive points must be distinct."; }
  methodSignature {
    implements Geometry.Interfaces.CurveThroughPointsConstructor {
      points source configuration.points;
      curve;
    }
  }
  configuration { parameter List<Point> points required; }
  algorithm {
    operation polyline;
    arguments { points = inputs.points; }
  }
}

MT Polyline {
  descriptor {
    version "0.11"; usage Template;  implementation Primitive;
  }
  naturalLanguage { summary "Native ordered open polyline through MT-supplied points. Consecutive points must be distinct."; useWhen "Use it to create a single open path of straight segments connecting an ordered list of points."; }
  methodSignature {
    value List<Point> points source configuration.points;
    output Curve curve;
  }
  configuration { parameter List<Point> points required; }
  algorithm {
    operation polyline;
  }
}

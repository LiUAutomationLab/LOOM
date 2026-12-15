MT Polyline {
  descriptor {
    version "0.11"; usage Template;  implementation Primitive;
  }
  about { summary "Native ordered open polyline through MT-supplied points. Consecutive points must be distinct."; useWhen "Use it to create a single open path of straight segments connecting an ordered list of points."; }
  outputs {
    value List<Point> points source parameters.points;
    output Curve curve;
  }
  parameters { parameter List<Point> points required; }
  steps {
    operation polyline;
  }
}

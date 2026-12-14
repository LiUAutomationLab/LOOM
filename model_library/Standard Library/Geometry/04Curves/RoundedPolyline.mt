MT RoundedPolyline {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A path of straight runs joined by tangent arcs: the polyline through the points with every corner rounded by one radius. Use it as the path of Sweep (bent bars, rails, channels), Path pattern and Rib. The radius must fit: an arc takes radius / tan(half the corner angle) off each side of its corner, and two arcs may not overlap, or an error says so. A corner that is already straight is left alone."; useWhen "Use it to create a path through points where every corner is rounded by one constant radius."; }
  methodSignature {
    values configuration;
    output Curve curve;
  }
  configuration {
    parameter List<Point> points required;
    parameter Length radius domain [0.000001 m,100 m] default 10 mm;
  }
  algorithm {
    operation roundedPolyline;
  }
}

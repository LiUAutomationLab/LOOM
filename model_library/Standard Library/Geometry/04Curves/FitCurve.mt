MT FitCurve {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A smooth B-spline that passes within the tolerance of measured points (a scanned edge, digitised offsets), and deviation, how far it strays from the farthest point."; useWhen "Use it to create a smooth curve from scattered measured points, like a scanned edge, within a set tolerance."; }
  outputs {
    output Curve curve;
    output Length deviation;
  }
  parameters {
    parameter List<Point> points required;
    parameter Length tolerance domain [0.000000001 m,0.01 m] default 0.01 mm;
  }
  steps {
    operation fitCurve;
  }
}

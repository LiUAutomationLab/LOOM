MT ControlCurve {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A smooth curve pulled by control points: it starts at the first, ends at the last and leans toward those between without touching them. Few points give a clean curve. degree 3 is the usual one, 5 is smoother over a long sweep. weights pulls harder at a point (more than 1) or less. closed makes a loop."; useWhen "Use it to draw the flowing lines a surface is built on. For a curve that must pass through its points use InterpolatedCurve."; }
  outputs {
    output Curve curve;
  }
  parameters {
    parameter List<Point> points required;
    parameter Integer degree domain [1,8] default 3;
    parameter List<Real> weights default [];
    parameter Boolean closed default false;
  }
  steps {
    operation controlCurve;
  }
}

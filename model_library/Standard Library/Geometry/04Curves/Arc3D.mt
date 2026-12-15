MT Arc3D {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "The exact circular arc from start through middle to end, in whatever plane the three points fix (Open CASCADE GC_MakeArcOfCircle). centre and radius are the circle; the curve can be swept along (Sweep, multi-section sweep, feature sweep), used for planes along a path and drawn. Three points on one line are refused."; useWhen "Use it to create a 3D arc from three points when you need the exact circle, centre, and radius."; }
  outputs {
    output Curve curve;
    output Point centre;
    output Length radius;
    output Length length;
  }
  parameters {
    parameter Point start required;
    parameter Point middle required;
    parameter Point end required;
  }
  steps {
    operation arc3d;
  }
}

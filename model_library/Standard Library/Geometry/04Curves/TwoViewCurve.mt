MT TwoViewCurve {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "One curve in space from two flat drawings of it: first is how it looks from one side (its side view), second how it looks from another (from above). The curve is where the two, each carried straight out of its plane, cross, so it looks exactly like each drawing from that side. The plane a drawing lies in is found by itself; give firstPlane or secondPlane for a straight line, which lies in many. length is the true length and loops how many separate curves the views agree on (curve is the longest)."; useWhen "Use it for the centre line or the edge of a curved product that is drawn in side view and top view, as a path, a guide or the edge of a surface; for a curve on a body use ProjectCurveToSurface."; }
  outputs {
    output Curve curve;
    output Length length;
    output Integer loops;
  }
  parameters {
    parameter Curve first required;
    parameter Curve second required;
    parameter Plane firstPlane optional;
    parameter Plane secondPlane optional;
  }
  steps {
    operation twoViewCurve;
  }
}

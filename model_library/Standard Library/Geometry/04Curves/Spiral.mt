MT Spiral {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A spiral curve, as the spiral of other CAD programs: it winds round a centre from startRadius to endRadius over turns (fractions allowed), on plane (the XY plane through centre when no plane is given), anticlockwise or clockwise seen from the plane's normal side. height above zero makes it rise along the normal while it winds (a conical spiral). The curve is one exact B-spline, usable as a sweep path, a guide or a cut outline."; useWhen "Use it for a clock spring, a scroll, a spiral groove or cam track, or any path that winds outward or inward round a centre."; }
  methodSignature {
    values configuration;
    output Curve curve;
  }
  configuration {
    parameter Plane plane optional;
    parameter Point centre optional;
    parameter Length startRadius domain [0 m,100 m] default 5 mm;
    parameter Length endRadius domain [0.000001 m,100 m] default 30 mm;
    parameter Real turns domain [0.05,500] default 3;
    parameter Length height domain [-100 m,100 m] default 0 m;
    parameter String hand domain ["anticlockwise", "clockwise"] default "anticlockwise";
  }
  algorithm {
    operation spiral;
  }
}

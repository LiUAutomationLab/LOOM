MT BlendCurve {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A curve that joins an end of one curve to an end of another and runs on from both: continuity G0 is a straight line, G1 leaves and arrives along the curves, G2 has their curvature too, G3 its change as well. The nearest ends are joined, or choose them with firstEnd and secondEnd. firstPull and secondPull say how far each end holds its direction: more than 1 is fuller, less is tighter."; useWhen "Use it to bridge two curves in space smoothly, for a path, a guide or the edge of a patch; to bridge two surfaces use BlendSurface, to round a corner in a sketch use a fillet."; }
  outputs {
    output Curve curve;
  }
  parameters {
    parameter Curve first required;
    parameter Curve second required;
    parameter String continuity domain ["G0", "G1", "G2", "G3"] default "G2";
    parameter String firstEnd domain ["nearest", "start", "end"] default "nearest";
    parameter String secondEnd domain ["nearest", "start", "end"] default "nearest";
    parameter Real firstPull domain [0.05,10] default 1;
    parameter Real secondPull domain [0.05,10] default 1;
  }
  steps {
    operation blendCurve;
  }
}

MT RebuildCurve {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "The same curve drawn again with few, evenly spread control points, so that a surface built on it is clean. count sets how many; 0 takes the fewest that stay within tolerance. keepEnds keeps the way the curve leaves its ends. deviation is how far it strays from the old curve."; useWhen "Use it on a traced, projected, scanned or joined curve before it carries a surface."; }
  outputs {
    output Curve curve;
    output Length deviation;
    output Integer count;
  }
  parameters {
    parameter Curve curve required;
    parameter Integer count domain [0,80] default 0;
    parameter Integer degree domain [2,7] default 3;
    parameter Length tolerance domain [0.000001 m,0.05 m] default 0.05 mm;
    parameter Boolean keepEnds default true;
  }
  steps {
    operation rebuildCurve;
  }
}

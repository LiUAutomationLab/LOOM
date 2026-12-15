MT SplineJoint {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Parallel splines (ISO 14, medium series) on a shaft and in the hub on it: click the round face of the shaft. The number, the inner diameter and the width of the splines are looked up from the shaft diameter (14 to 82 mm); the hub has to be drilled to that inner diameter. length 0 runs over the whole step, else from its nearer end. Shaft and hub come back changed."; useWhen "Use it where a hub has to turn with the shaft and may slide on it, or the torque is too high for a key."; }
  outputs {
    output Solid shaft;
    output Solid hub;
  }
  parameters {
    parameter Solid shaft required;
    parameter Solid hub required;
    parameter List<Point> at required;
    parameter Length length domain [0 m,10 m] default 0 m;
  }
  steps {
    operation splineJoint;
  }
}

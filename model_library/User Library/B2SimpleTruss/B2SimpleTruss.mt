MT B2SimpleTruss {
  descriptor {
    version "0.13"; usage Instance;
  }
  about { summary "Independent B2 benchmark: explicit baseline and reusable truss; eight runs means sixteen subdivisions and seventeen joints."; }
  outputs {
    output List<Curve> beams source steps.truss.beams;
    output List<Solid> joints source steps.truss.joints;
    output List<Point> jointCenters source steps.truss.jointCenters;
    output Line baseline source steps.baseline.line;
  }
  parameters {
    parameter Integer runCount domain [2,64] default 8;
    parameter Length length domain [0.001 m,1000 m] default 8 m;
    parameter Length height domain [0.001 m,1000 m] default 2 m;
    parameter Length jointRadius domain [0.000001 m,10 m] default 0.08 m;
  }

  steps {
    module Geometry.Curves.LineAlongX baseline;
    module B2SimpleTruss.library.Truss truss;

    baseline.length = inputs.length;
    truss.baseline = steps.baseline.line;
    truss.runCount = inputs.runCount;
    truss.height = inputs.height;
    truss.jointRadius = inputs.jointRadius;
  }
}

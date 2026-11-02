MT B2SimpleTruss {
  descriptor {
    version "0.13"; usage Instance;
  }
  naturalLanguage { summary "Independent B2 benchmark: explicit baseline and reusable truss; eight runs means sixteen subdivisions and seventeen joints."; }
  methodSignature {
    value Integer runCount source configuration.runCount;
    value Length length source configuration.length;
    value Length height source configuration.height;
    value Length jointRadius source configuration.jointRadius;
    output List<Curve> beams source algorithm.truss.beams;
    output List<Solid> joints source algorithm.truss.joints;
    output List<Point> jointCenters source algorithm.truss.jointCenters;
    output Line baseline source algorithm.baseline.line;
  }
  configuration {
    parameter Integer runCount domain [2,64] default 24;
    parameter Length length domain [0.001 m,1000 m] default 18.0 m;
    parameter Length height domain [0.001 m,1000 m] default 3.5 m;
    parameter Length jointRadius domain [0.000001 m,10 m] default 0.12 m;
  }

  algorithm {
    module Geometry.Curves.LineAlongX baseline;
    module B2SimpleTruss.library.Truss truss;

    baseline.length = configuration.length;
    truss.baseline = algorithm.baseline.line;
    truss.runCount = configuration.runCount;
    truss.height = configuration.height;
    truss.jointRadius = configuration.jointRadius;
  }
}

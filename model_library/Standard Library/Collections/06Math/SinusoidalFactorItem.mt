MT SinusoidalFactorItem {
  descriptor {
    version "0.8"; usage Template;
  }
  methodSignature {
    values configuration;
    output Real result source algorithm.operation.factor;
  }
  configuration {
    parameter Real item required;
    parameter Ratio context required;
  }

  algorithm {
    module Collections.Math.SinusoidalFactor operation;

    operation.fraction = inputs.item;
    operation.variation = inputs.context;
  }
  naturalLanguage {
    summary "Evaluate the shared sinusoidal factor for one fractional item.";
  }
}

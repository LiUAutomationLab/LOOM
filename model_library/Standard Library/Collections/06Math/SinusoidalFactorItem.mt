MT SinusoidalFactorItem {
  descriptor {
    version "0.8"; usage Template;
  }
  outputs {
    output Real result source steps.operation.factor;
  }
  parameters {
    parameter Real item required;
    parameter Ratio context required;
  }

  steps {
    module Collections.Math.SinusoidalFactor operation;

    operation.fraction = inputs.item;
    operation.variation = inputs.context;
  }
  about {
    summary "Evaluate the shared sinusoidal factor for one fractional item.";
  }
}

MT RatioInput {
  descriptor {
    version "0.8"; usage Template; role ParameterInput;
  }
  outputs {
    value Ratio value source parameters.value;
    output Ratio value source steps.bound;
  }
  parameters { parameter Ratio value default 0; }
  steps {
    let Ratio bound = inputs.value;
  }
  about {
    summary "Expose a configurable ratio value to a composition."; useWhen "Expose a configurable ratio value to a composition, for a real number use RealInput.";
  }
}

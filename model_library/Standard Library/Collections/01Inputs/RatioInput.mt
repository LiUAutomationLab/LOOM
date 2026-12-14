MT RatioInput {
  descriptor {
    version "0.8"; usage Template; role ParameterInput;
  }
  methodSignature {
    value Ratio value source configuration.value;
    output Ratio value source algorithm.bound;
  }
  configuration { parameter Ratio value default 0; }
  algorithm {
    let Ratio bound = inputs.value;
  }
  naturalLanguage {
    summary "Expose a configurable ratio value to a composition."; useWhen "Expose a configurable ratio value to a composition, for a real number use RealInput.";
  }
}

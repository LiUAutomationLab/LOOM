MT IntegerInput {
  descriptor {
    version "0.6"; usage Template; role ParameterInput;
  }
  naturalLanguage { summary "Expose an explicitly bound Integer as an input component. The typed value passes through unchanged."; }
  methodSignature {
    input Integer value source configuration.value;
    output Integer value source algorithm.bound;
  }
  configuration { parameter Integer value default 0; }
  algorithm {
    let Integer bound = inputs.value;
  }
}

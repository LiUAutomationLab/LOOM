MT IntegerInput {
  descriptor {
    version "0.6"; usage Template; role ParameterInput;
  }
  about { summary "Expose an explicitly bound Integer as an input component. The typed value passes through unchanged."; useWhen "Expose a single integer value as an input component, for a list of integers use IntegerListInput."; }
  outputs {
    value Integer value source parameters.value;
    output Integer value source steps.bound;
  }
  parameters { parameter Integer value default 0; }
  steps {
    let Integer bound = inputs.value;
  }
}

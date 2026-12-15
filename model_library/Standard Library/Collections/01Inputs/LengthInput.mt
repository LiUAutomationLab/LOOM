MT LengthInput {
  descriptor {
    version "0.8"; usage Template; role ParameterInput;
  }
  outputs {
    value Length value source parameters.value;
    output Length value source steps.bound;
  }
  parameters { parameter Length value default 0 m; }
  steps {
    let Length bound = inputs.value;
  }
  about {
    summary "Expose a configurable length value to a composition."; useWhen "Use it to expose a configurable length value to a composition, for a real number use RealInput.";
  }
}

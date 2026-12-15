MT RealInput {
  descriptor {
    version "0.8"; usage Template; role ParameterInput;
  }
  outputs {
    value Real value source parameters.value;
    output Real value source steps.bound;
  }
  parameters { parameter Real value default 0; }
  steps {
    let Real bound = inputs.value;
  }
  about {
    summary "Expose a configurable real value to a composition."; useWhen "Use it to expose a configurable real value to a composition.";
  }
}

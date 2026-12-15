MT AngleInput {
  descriptor {
    version "0.8"; usage Template; role ParameterInput;
  }
  outputs {
    value Angle value source parameters.value;
    output Angle value source steps.bound;
  }
  parameters { parameter Angle value default 0 deg; }
  steps {
    let Angle bound = inputs.value;
  }
  about {
    summary "Expose a configurable angle value to a composition."; useWhen "Use it when you need to expose a configurable angle value to a composition.";
  }
}

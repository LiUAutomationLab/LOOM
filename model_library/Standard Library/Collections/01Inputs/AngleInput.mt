MT AngleInput {
  descriptor {
    version "0.8"; usage Template; role ParameterInput;
  }
  methodSignature {
    value Angle value source configuration.value;
    output Angle value source algorithm.bound;
  }
  configuration { parameter Angle value default 0 deg; }
  algorithm {
    let Angle bound = inputs.value;
  }
  naturalLanguage {
    summary "Expose a configurable angle value to a composition."; useWhen "Use it when you need to expose a configurable angle value to a composition.";
  }
}

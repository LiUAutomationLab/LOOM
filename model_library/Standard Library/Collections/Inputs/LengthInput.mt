MT LengthInput {
  descriptor {
    version "0.8"; usage Template; role ParameterInput;
  }
  methodSignature {
    value Length value source configuration.value;
    output Length value source algorithm.bound;
  }
  configuration { parameter Length value default 0 m; }
  algorithm {
    let Length bound = inputs.value;
  }
  naturalLanguage {
    summary "Expose a configurable length value to a composition.";
  }
}

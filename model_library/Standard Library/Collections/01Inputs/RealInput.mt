MT RealInput {
  descriptor {
    version "0.8"; usage Template; role ParameterInput;
  }
  methodSignature {
    value Real value source configuration.value;
    output Real value source algorithm.bound;
  }
  configuration { parameter Real value default 0; }
  algorithm {
    let Real bound = inputs.value;
  }
  naturalLanguage {
    summary "Expose a configurable real value to a composition."; useWhen "Use it to expose a configurable real value to a composition.";
  }
}

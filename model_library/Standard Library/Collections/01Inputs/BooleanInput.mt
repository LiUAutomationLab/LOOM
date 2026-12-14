MT BooleanInput {
  descriptor {
    version "0.12"; usage Template; role ParameterInput;
  }
  methodSignature {
    value Boolean value source configuration.value;
    output Boolean value source algorithm.result;
  }
  configuration {
    parameter Boolean value default false;
  }
  algorithm {
    let Boolean result = inputs.value;
  }

  naturalLanguage {
    summary "Expose a configurable Boolean value to a composition."; useWhen "Expose a single configurable true or false value to a composition.";
  }
}


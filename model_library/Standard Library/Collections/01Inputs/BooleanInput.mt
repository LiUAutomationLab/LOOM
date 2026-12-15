MT BooleanInput {
  descriptor {
    version "0.12"; usage Template; role ParameterInput;
  }
  outputs {
    value Boolean value source parameters.value;
    output Boolean value source steps.result;
  }
  parameters {
    parameter Boolean value default false;
  }
  steps {
    let Boolean result = inputs.value;
  }

  about {
    summary "Expose a configurable Boolean value to a composition."; useWhen "Expose a single configurable true or false value to a composition.";
  }
}


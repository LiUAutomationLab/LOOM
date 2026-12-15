MT BooleanOutput {
  descriptor {
    version "0.12"; usage Template;
  }
  outputs {
    value Boolean value source parameters.value;
    output Boolean value source steps.result;
  }
  parameters {
    parameter Boolean value required;
  }
  steps {
    let Boolean result = inputs.value;
  }

  about {
    summary "Publish a Boolean value without changing it.";
  }
}


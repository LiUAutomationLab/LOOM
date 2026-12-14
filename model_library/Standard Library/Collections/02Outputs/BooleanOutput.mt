MT BooleanOutput {
  descriptor {
    version "0.12"; usage Template;
  }
  methodSignature {
    value Boolean value source configuration.value;
    output Boolean value source algorithm.result;
  }
  configuration {
    parameter Boolean value required;
  }
  algorithm {
    let Boolean result = inputs.value;
  }

  naturalLanguage {
    summary "Publish a Boolean value without changing it.";
  }
}


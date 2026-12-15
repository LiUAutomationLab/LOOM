MT Not {
  descriptor {
    version "0.12"; usage Template;
  }
  outputs {
    value Boolean value source parameters.value;
    output Boolean result source steps.result;
  }
  parameters {
    parameter Boolean value required;
  }
  steps {
    let Boolean result = not inputs.value;
  }

  about {
    summary "The opposite of a true/false value: true becomes false and false becomes true."; useWhen "Use it to flip a Boolean value, such as inverting a condition before passing it to other logic operations.";
  }
}


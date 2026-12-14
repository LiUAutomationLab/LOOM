MT Not {
  descriptor {
    version "0.12"; usage Template;
  }
  methodSignature {
    value Boolean value source configuration.value;
    output Boolean result source algorithm.result;
  }
  configuration {
    parameter Boolean value required;
  }
  algorithm {
    let Boolean result = not inputs.value;
  }

  naturalLanguage {
    summary "The opposite of a true/false value: true becomes false and false becomes true."; useWhen "Use it to flip a Boolean value, such as inverting a condition before passing it to other logic operations.";
  }
}


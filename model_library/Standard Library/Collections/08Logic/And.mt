MT And {
  descriptor {
    version "0.12"; usage Template;
  }
  outputs {
    output Boolean result source steps.result;
  }
  parameters {
    parameter Boolean left required;
    parameter Boolean right required;
  }
  steps {
    let Boolean result = inputs.left and inputs.right;
  }

  about {
    summary "Return true when both Boolean inputs are true."; useWhen "Use it to check if two conditions are both true, unlike Or which passes if either is true.";
  }
}


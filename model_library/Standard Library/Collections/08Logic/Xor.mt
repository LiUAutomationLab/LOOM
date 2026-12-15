MT Xor {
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
    let Boolean result = inputs.left != inputs.right;
  }

  about {
    summary "Return true when exactly one Boolean input is true."; useWhen "Use it when you need a true result only if exactly one of two conditions is met, not both.";
  }
}


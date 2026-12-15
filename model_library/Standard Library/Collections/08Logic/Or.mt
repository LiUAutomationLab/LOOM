MT Or {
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
    let Boolean result = inputs.left or inputs.right;
  }

  about {
    summary "Return true when either Boolean input is true."; useWhen "Use it when a condition should hold if either of two Boolean inputs is true, unlike And which requires both.";
  }
}


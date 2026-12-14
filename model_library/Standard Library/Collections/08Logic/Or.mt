MT Or {
  descriptor {
    version "0.12"; usage Template;
  }
  methodSignature {
    values configuration;
    output Boolean result source algorithm.result;
  }
  configuration {
    parameter Boolean left required;
    parameter Boolean right required;
  }
  algorithm {
    let Boolean result = inputs.left or inputs.right;
  }

  naturalLanguage {
    summary "Return true when either Boolean input is true."; useWhen "Use it when a condition should hold if either of two Boolean inputs is true, unlike And which requires both.";
  }
}


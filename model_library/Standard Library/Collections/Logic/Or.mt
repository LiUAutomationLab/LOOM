MT Or {
  descriptor {
    version "0.12"; usage Template;
  }
  methodSignature {
    input Boolean left source configuration.left;
    input Boolean right source configuration.right;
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
    summary "Return true when either Boolean input is true.";
  }
}


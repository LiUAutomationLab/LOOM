MT Xor {
  descriptor {
    version "0.12"; usage Template;
  }
  methodSignature {
    value Boolean left source configuration.left;
    value Boolean right source configuration.right;
    output Boolean result source algorithm.result;
  }
  configuration {
    parameter Boolean left required;
    parameter Boolean right required;
  }
  algorithm {
    let Boolean result = inputs.left != inputs.right;
  }

  naturalLanguage {
    summary "Return true when exactly one Boolean input is true.";
  }
}


MT Xor {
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
    let Boolean result = inputs.left != inputs.right;
  }

  naturalLanguage {
    summary "Return true when exactly one Boolean input is true."; useWhen "Use it when you need a true result only if exactly one of two conditions is met, not both.";
  }
}


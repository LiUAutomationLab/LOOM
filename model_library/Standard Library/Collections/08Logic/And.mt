MT And {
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
    let Boolean result = inputs.left and inputs.right;
  }

  naturalLanguage {
    summary "Return true when both Boolean inputs are true."; useWhen "Use it to check if two conditions are both true, unlike Or which passes if either is true.";
  }
}


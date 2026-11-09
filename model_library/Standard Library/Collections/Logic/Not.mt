MT Not {
  descriptor {
    version "0.12"; usage Template;
  }
  methodSignature {
    input Boolean value source configuration.value;
    output Boolean result source algorithm.result;
  }
  configuration {
    parameter Boolean value required;
  }
  algorithm {
    let Boolean result = not inputs.value;
  }

  naturalLanguage {
    summary "Invert one Boolean input.";
  }
}


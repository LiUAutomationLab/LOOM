MT SubtractInteger {
  descriptor {
    version "0.8"; usage Template;
  }
  methodSignature {
    value Integer left source configuration.left;
    value Integer right source configuration.right;
    output Integer difference source algorithm.difference;
  }
  configuration {
    parameter Integer left required;
    parameter Integer right required;
  }
  algorithm {
    let Integer difference = inputs.left - inputs.right;
  }
  naturalLanguage {
    summary "Subtract the right integer from the left integer.";
  }
}

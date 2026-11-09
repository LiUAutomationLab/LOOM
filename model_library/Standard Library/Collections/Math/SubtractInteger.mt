MT SubtractInteger {
  descriptor {
    version "0.8"; usage Template;
  }
  methodSignature {
    input Integer left source configuration.left;
    input Integer right source configuration.right;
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

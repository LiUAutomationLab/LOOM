MT SubtractInteger {
  descriptor {
    version "0.8"; usage Template;
  }
  methodSignature {
    values configuration;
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
    summary "Subtract the right integer from the left integer."; useWhen "Use it to subtract one integer from another when both values are integers, for example to adjust a count by one.";
  }
}

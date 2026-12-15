MT SubtractInteger {
  descriptor {
    version "0.8"; usage Template;
  }
  outputs {
    output Integer difference source steps.difference;
  }
  parameters {
    parameter Integer left required;
    parameter Integer right required;
  }
  steps {
    let Integer difference = inputs.left - inputs.right;
  }
  about {
    summary "Subtract the right integer from the left integer."; useWhen "Use it to subtract one integer from another when both values are integers, for example to adjust a count by one.";
  }
}

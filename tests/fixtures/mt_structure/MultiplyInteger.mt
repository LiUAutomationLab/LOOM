MT MultiplyInteger {
  descriptor { version "0.16"; usage Template; execution Dataflow; }
  methodSignature {
    value Integer left source configuration.left;
    value Integer right source configuration.right;
    output Integer product source expressions.product;
  }
  configuration {
    parameter Integer left required;
    parameter Integer right required;
  }
  expressions {
    let Integer product = inputs.left * inputs.right;
  }
}

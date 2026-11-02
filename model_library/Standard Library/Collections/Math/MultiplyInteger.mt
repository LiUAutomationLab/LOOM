MT MultiplyInteger {
  descriptor {
    version "0.13"; usage Template;
  }
  naturalLanguage { summary "Typed integer multiplication, usable as a real MT component or an equivalent named expression."; }
  methodSignature {
    value Integer left source configuration.left;
    value Integer right source configuration.right;
    output Integer product source algorithm.product;
  }
  configuration {
    parameter Integer left required;
    parameter Integer right required;
  }
  algorithm {
    let Integer product = inputs.left * inputs.right;
  }

}


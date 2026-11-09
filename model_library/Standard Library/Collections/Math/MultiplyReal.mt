MT MultiplyReal {
  descriptor {
    version "0.8"; usage Template;
  }
  methodSignature {
    input Real left source configuration.left;
    input Real right source configuration.right;
    output Real product source algorithm.product;
  }
  configuration {
    parameter Real left required;
    parameter Real right required;
  }
  algorithm {
    let Real product = inputs.left * inputs.right;
  }
  naturalLanguage {
    summary "Multiply two real values.";
  }
}

MT MultiplyInteger {
  descriptor {
    version "0.13"; usage Template;
  }
  naturalLanguage { summary "Typed integer multiplication, usable as a real MT component or an equivalent named expression."; useWhen "Use it to multiply two integer values, for example to double a run count, when the result must stay an integer."; }
  methodSignature {
    values configuration;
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


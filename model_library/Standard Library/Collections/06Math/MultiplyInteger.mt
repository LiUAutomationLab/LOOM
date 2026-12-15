MT MultiplyInteger {
  descriptor {
    version "0.13"; usage Template;
  }
  about { summary "Typed integer multiplication, usable as a real MT component or an equivalent named expression."; useWhen "Use it to multiply two integer values, for example to double a run count, when the result must stay an integer."; }
  outputs {
    output Integer product source steps.product;
  }
  parameters {
    parameter Integer left required;
    parameter Integer right required;
  }
  steps {
    let Integer product = inputs.left * inputs.right;
  }

}


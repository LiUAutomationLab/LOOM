MT MultiplyReal {
  descriptor {
    version "0.8"; usage Template;
  }
  outputs {
    output Real product source steps.product;
  }
  parameters {
    parameter Real left required;
    parameter Real right required;
  }
  steps {
    let Real product = inputs.left * inputs.right;
  }
  about {
    summary "Multiplies two numbers and gives their product, for values built from other values in a model graph."; useWhen "Use it to multiply two real numbers derived from other model values, for example to scale a wave value by a variation input.";
  }
}

MT AddReal {
  descriptor {
    version "0.8"; usage Template;
  }
  outputs {
    output Real sum source steps.sum;
  }
  parameters {
    parameter Real left required;
    parameter Real right required;
  }
  steps {
    let Real sum = inputs.left + inputs.right;
  }
  about {
    summary "Adds two numbers and gives their sum, for values built from other values in a model graph."; useWhen "Use it to add two real numbers in a model graph, when you need their sum rather than a product or difference.";
  }
}

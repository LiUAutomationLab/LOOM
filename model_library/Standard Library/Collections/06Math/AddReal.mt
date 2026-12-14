MT AddReal {
  descriptor {
    version "0.8"; usage Template;
  }
  methodSignature {
    values configuration;
    output Real sum source algorithm.sum;
  }
  configuration {
    parameter Real left required;
    parameter Real right required;
  }
  algorithm {
    let Real sum = inputs.left + inputs.right;
  }
  naturalLanguage {
    summary "Adds two numbers and gives their sum, for values built from other values in a model graph."; useWhen "Use it to add two real numbers in a model graph, when you need their sum rather than a product or difference.";
  }
}

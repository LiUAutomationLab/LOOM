MT AddReal {
  descriptor {
    version "0.8"; usage Template;
  }
  methodSignature {
    value Real left source configuration.left;
    value Real right source configuration.right;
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
    summary "Add two real values.";
  }
}

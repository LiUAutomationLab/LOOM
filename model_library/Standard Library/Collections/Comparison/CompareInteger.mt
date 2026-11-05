MT CompareInteger {
  descriptor {
    version "0.12"; usage Template;
  }
  naturalLanguage { summary "Exact comparisons after unit normalization. No implicit geometric tolerance."; }
  methodSignature {
    input Integer left source configuration.left;
    input Integer right source configuration.right;
    output Boolean less source algorithm.less;
    output Boolean equal source algorithm.equal;
    output Boolean greater source algorithm.greater;
  }
  configuration {
    parameter Integer left required;
    parameter Integer right required;
  }
  algorithm {
    let Boolean less = inputs.left < inputs.right;
    let Boolean equal = inputs.left == inputs.right;
    let Boolean greater = inputs.left > inputs.right;
  }

}


MT CompareInteger {
  descriptor {
    version "0.12"; usage Template;
  }
  naturalLanguage { summary "Exact comparisons after unit normalization. No implicit geometric tolerance."; useWhen "Use it to compare two integer values for equality or order, choosing CompareLength or CompareReal for non-integer types."; }
  methodSignature {
    values configuration;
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


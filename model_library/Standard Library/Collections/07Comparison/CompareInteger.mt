MT CompareInteger {
  descriptor {
    version "0.12"; usage Template;
  }
  about { summary "Compares two values in any units. Values that agree to one part in 1e9 are equal, as with == in an expression."; useWhen "Use it to compare two integer values for equality or order, choosing CompareLength or CompareReal for non-integer types."; }
  outputs {
    output Boolean less source steps.less;
    output Boolean equal source steps.equal;
    output Boolean greater source steps.greater;
  }
  parameters {
    parameter Integer left required;
    parameter Integer right required;
  }
  steps {
    let Boolean less = inputs.left < inputs.right;
    let Boolean equal = inputs.left == inputs.right;
    let Boolean greater = inputs.left > inputs.right;
  }

}


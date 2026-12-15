MT CompareLength {
  descriptor {
    version "0.12"; usage Template;
  }
  about { summary "Compares two lengths in any units. Lengths that agree to one part in 1e9 are equal, as with == in an expression."; useWhen "Use it to compare two Length values for equality, less-than, or greater-than relationships."; }
  outputs {
    output Boolean less source steps.less;
    output Boolean equal source steps.equal;
    output Boolean greater source steps.greater;
  }
  parameters {
    parameter Length left required;
    parameter Length right required;
  }
  steps {
    let Boolean less = inputs.left < inputs.right;
    let Boolean equal = inputs.left == inputs.right;
    let Boolean greater = inputs.left > inputs.right;
  }

}


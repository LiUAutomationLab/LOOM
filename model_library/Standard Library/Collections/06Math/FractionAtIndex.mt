MT FractionAtIndex {
  descriptor {
    version "0.8"; usage Template;
  }
  outputs {
    output Real result source steps.operation.quotient;
  }
  parameters {
    parameter Integer item required;
    parameter Integer context required;
  }

  steps {
    module Collections.Math.DivideInteger operation;

    operation.numerator = inputs.item;
    operation.denominator = inputs.context;
  }
  about {
    summary "Divide an integer item by its shared integer context."; useWhen "Use it to divide an integer by a shared context value, returning a real result.";
  }
}

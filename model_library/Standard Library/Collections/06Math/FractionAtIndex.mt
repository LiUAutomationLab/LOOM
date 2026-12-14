MT FractionAtIndex {
  descriptor {
    version "0.8"; usage Template;
  }
  methodSignature {
    values configuration;
    output Real result source algorithm.operation.quotient;
  }
  configuration {
    parameter Integer item required;
    parameter Integer context required;
  }

  algorithm {
    module Collections.Math.DivideInteger operation;

    operation.numerator = inputs.item;
    operation.denominator = inputs.context;
  }
  naturalLanguage {
    summary "Divide an integer item by its shared integer context."; useWhen "Use it to divide an integer by a shared context value, returning a real result.";
  }
}

MT FractionAtIndex {
  descriptor {
    version "0.8"; usage Template;
  }
  methodSignature {
    input Integer item source configuration.item;
    input Integer context source configuration.context;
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
    summary "Divide an integer item by its shared integer context.";
  }
}

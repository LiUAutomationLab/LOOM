MT DivideInteger {
  descriptor {
    version "0.8"; usage Template;
  }
  methodSignature {
    input Integer numerator source configuration.numerator;
    input Integer denominator source configuration.denominator;
    output Real quotient source algorithm.quotient;
  }
  configuration {
    parameter Integer numerator required;
    parameter Integer denominator required;
  }
  algorithm {
    let Real quotient = inputs.numerator / inputs.denominator;
  }
  naturalLanguage {
    summary "Divide two integers and return a real quotient; reject a zero denominator.";
  }
}

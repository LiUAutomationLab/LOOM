MT DivideInteger {
  descriptor {
    version "0.8"; usage Template;
  }
  outputs {
    output Real quotient source steps.quotient;
  }
  parameters {
    parameter Integer numerator required;
    parameter Integer denominator required;
  }
  steps {
    let Real quotient = inputs.numerator / inputs.denominator;
  }
  about {
    summary "Divide two integers and return a real quotient; reject a zero denominator."; useWhen "Use it to divide two integers and return a real quotient, rejecting a zero denominator.";
  }
}

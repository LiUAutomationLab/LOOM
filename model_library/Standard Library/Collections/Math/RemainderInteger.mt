MT RemainderInteger {
  descriptor {
    version "0.12"; usage Template;
  }
  naturalLanguage { summary "Nonnegative remainder for a strictly positive divisor."; }
  methodSignature {
    value Integer value source configuration.value;
    value Integer divisor source configuration.divisor;
    output Integer remainder source algorithm.remainder;
  }
  configuration {
    parameter Integer value required;
    parameter Integer divisor required;
  }
  algorithm {
    let Integer remainder = inputs.value % inputs.divisor;
  }

}


MT RemainderInteger {
  descriptor {
    version "0.12"; usage Template;
  }
  about { summary "Nonnegative remainder for a strictly positive divisor."; }
  outputs {
    output Integer remainder source steps.remainder;
  }
  parameters {
    parameter Integer value required;
    parameter Integer divisor required;
  }
  steps {
    let Integer remainder = inputs.value % inputs.divisor;
  }

}


MT ScaleLength {
  descriptor {
    version "0.8"; usage Template;
  }
  outputs {
    output Length scaled source steps.scaled;
  }
  parameters {
    parameter Length length required;
    parameter Real factor required;
  }
  steps {
    let Length scaled = inputs.length * inputs.factor;
  }
  about {
    summary "Multiply a length by a dimensionless factor."; useWhen "Use it to multiply a length by a dimensionless factor, for multiplying two plain numbers use MultiplyReal.";
  }
}

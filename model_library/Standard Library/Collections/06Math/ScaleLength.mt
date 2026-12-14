MT ScaleLength {
  descriptor {
    version "0.8"; usage Template;
  }
  methodSignature {
    values configuration;
    output Length scaled source algorithm.scaled;
  }
  configuration {
    parameter Length length required;
    parameter Real factor required;
  }
  algorithm {
    let Length scaled = inputs.length * inputs.factor;
  }
  naturalLanguage {
    summary "Multiply a length by a dimensionless factor."; useWhen "Use it to multiply a length by a dimensionless factor, for multiplying two plain numbers use MultiplyReal.";
  }
}

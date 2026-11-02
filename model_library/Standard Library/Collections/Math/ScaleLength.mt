MT ScaleLength {
  descriptor {
    version "0.8"; usage Template;
  }
  methodSignature {
    value Length length source configuration.length;
    value Real factor source configuration.factor;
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
    summary "Multiply a length by a dimensionless factor.";
  }
}

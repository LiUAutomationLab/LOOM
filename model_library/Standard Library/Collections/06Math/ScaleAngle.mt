MT ScaleAngle {
  descriptor {
    version "0.8"; usage Template;
  }
  methodSignature {
    values configuration;
    output Angle scaled source algorithm.scaled;
  }
  configuration {
    parameter Angle angle required;
    parameter Real factor required;
  }
  algorithm {
    let Angle scaled = inputs.angle * inputs.factor;
  }
  naturalLanguage {
    summary "Multiply an angle by a dimensionless factor."; useWhen "Use it to multiply an angle by a dimensionless factor, for multiplying lengths use ScaleLength.";
  }
}

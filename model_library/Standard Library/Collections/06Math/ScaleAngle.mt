MT ScaleAngle {
  descriptor {
    version "0.8"; usage Template;
  }
  outputs {
    output Angle scaled source steps.scaled;
  }
  parameters {
    parameter Angle angle required;
    parameter Real factor required;
  }
  steps {
    let Angle scaled = inputs.angle * inputs.factor;
  }
  about {
    summary "Multiply an angle by a dimensionless factor."; useWhen "Use it to multiply an angle by a dimensionless factor, for multiplying lengths use ScaleLength.";
  }
}

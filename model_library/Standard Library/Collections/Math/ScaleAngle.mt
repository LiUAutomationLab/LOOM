MT ScaleAngle {
  descriptor {
    version "0.8"; usage Template;
  }
  methodSignature {
    value Angle angle source configuration.angle;
    value Real factor source configuration.factor;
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
    summary "Multiply an angle by a dimensionless factor.";
  }
}

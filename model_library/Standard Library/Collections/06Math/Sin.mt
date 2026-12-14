MT Sin {
  descriptor {
    version "0.8"; usage Template;
  }
  methodSignature {
    value Angle angle source configuration.angle;
    output Real value source algorithm.value;
  }
  configuration {
    parameter Angle angle required;
  }
  algorithm {
    let Real value = sin(inputs.angle);
  }
  naturalLanguage {
    summary "Evaluate the sine of an angle, preserving explicit angle units."; useWhen "Use it to compute the sine of an angle with explicit units, returning a real value for model calculations.";
  }
}

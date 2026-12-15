MT Sin {
  descriptor {
    version "0.8"; usage Template;
  }
  outputs {
    value Angle angle source parameters.angle;
    output Real value source steps.value;
  }
  parameters {
    parameter Angle angle required;
  }
  steps {
    let Real value = sin(inputs.angle);
  }
  about {
    summary "Evaluate the sine of an angle, preserving explicit angle units."; useWhen "Use it to compute the sine of an angle with explicit units, returning a real value for model calculations.";
  }
}

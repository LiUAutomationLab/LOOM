MT SinusoidalFactor {
  descriptor {
    version "0.8"; usage Template;
  }
  naturalLanguage { summary "A reusable scalar law composed from angle scaling, sine, multiplication and addition in MT."; useWhen "Use it to compute a sinusoidal factor from a fraction and variation, combining angle scaling, sine, multiplication, and addition."; }
  methodSignature {
    values configuration;
    output Real factor source algorithm.result.sum;
  }
  configuration {
    parameter Real fraction required;
    parameter Ratio variation required;
  }

  algorithm {
    module Collections.Math.ScaleAngle angle;
    module Collections.Math.Sin wave;
    module Collections.Math.MultiplyReal amplitude;
    module Collections.Math.AddReal result;

    angle.angle = 360 deg;
    angle.factor = inputs.fraction;
    wave.angle = algorithm.angle.scaled;
    amplitude.left = inputs.variation;
    amplitude.right = algorithm.wave.value;
    result.left = 1;
    result.right = algorithm.amplitude.product;
  }
}

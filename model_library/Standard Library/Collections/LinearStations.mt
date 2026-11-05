MT LinearStations {
  descriptor {
    version "0.8"; usage Template;
  }
  naturalLanguage { summary "Equal station spacing and sinusoidal radius variation composed from reusable collection and math MT components."; }
  methodSignature {
    input Integer count source configuration.count;
    input Length length source configuration.length;
    input Length radius source configuration.radius;
    input Ratio variation source configuration.variation;
    output List<Station> stations source algorithm.pairs.stations;
    output List<Length> positions source algorithm.positions.results;
    output List<Length> radii source algorithm.radii.results;
    output Integer count source algorithm.size.count;
  }
  configuration {
    parameter Integer count domain [2, 64] default 7;
    parameter Length length domain [0.01 m, 100 m] default 10 m;
    parameter Length radius domain [0.01 m, 10 m] default 1 m;
    parameter Ratio variation domain [0, 0.9] default 0.3;
  }

  algorithm {
    module Collections.Inputs.IntegerInput countInput;
    module Collections.Inputs.LengthInput lengthInput;
    module Collections.Inputs.LengthInput radiusInput;
    module Collections.Inputs.RatioInput variationInput;
    module Collections.Range indices;
    module Collections.Math.SubtractInteger steps;
    module Collections.Loop<Integer, Real> fractions;
    module Collections.Loop<Real, Length> positions;
    module Collections.Loop<Real, Real> factors;
    module Collections.Loop<Real, Length> radii;
    module Collections.StationPairs pairs;
    module Collections.CountItems<Integer> size;

    countInput.value = inputs.count;
    lengthInput.value = inputs.length;
    radiusInput.value = inputs.radius;
    variationInput.value = inputs.variation;
    indices.start = 0;
    indices.step = 1;
    indices.count = algorithm.countInput.value;
    steps.left = algorithm.countInput.value;
    steps.right = 1;
    fractions.items = algorithm.indices.values;
    fractions.method = bind(Collections.Math.FractionAtIndex, algorithm.steps.difference);
    positions.items = algorithm.fractions.results;
    positions.method = bind(Collections.Math.ScaleLengthItem, algorithm.lengthInput.value);
    factors.items = algorithm.fractions.results;
    factors.method = bind(Collections.Math.SinusoidalFactorItem, algorithm.variationInput.value);
    radii.items = algorithm.factors.results;
    radii.method = bind(Collections.Math.ScaleLengthItem, algorithm.radiusInput.value);
    pairs.positions = algorithm.positions.results;
    pairs.radii = algorithm.radii.results;
    size.items = algorithm.indices.values;
  }
}

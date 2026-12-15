MT LinearStations {
  descriptor {
    version "0.8"; usage Template;
  }
  about { summary "Equal station spacing and sinusoidal radius variation composed from reusable collection and math MT components."; useWhen "Use it to generate station positions and radii with equal spacing and sinusoidal variation from a base radius."; }
  outputs {
    output List<Station> stations source steps.pairs.stations;
    output List<Length> positions source steps.positions.results;
    output List<Length> radii source steps.radii.results;
    output Integer count source steps.size.count;
  }
  parameters {
    parameter Integer count domain [2, 64] default 7;
    parameter Length length domain [0.01 m, 100 m] default 10 m;
    parameter Length radius domain [0.01 m, 10 m] default 1 m;
    parameter Ratio variation domain [0, 0.9] default 0.3;
  }

  steps {
    module Collections.Inputs.IntegerInput countInput;
    module Collections.Inputs.LengthInput lengthInput;
    module Collections.Inputs.LengthInput radiusInput;
    module Collections.Inputs.RatioInput variationInput;
    module Collections.Sequences.Range indices;
    module Collections.Math.SubtractInteger gaps;
    module Collections.Maps.Map<Integer, Real> fractions;
    module Collections.Maps.Map<Real, Length> positions;
    module Collections.Maps.Map<Real, Real> factors;
    module Collections.Maps.Map<Real, Length> radii;
    module Collections.Sequences.StationPairs pairs;
    module Collections.Lists.CountItems<Integer> size;

    countInput.value = inputs.count;
    lengthInput.value = inputs.length;
    radiusInput.value = inputs.radius;
    variationInput.value = inputs.variation;
    indices.start = 0;
    indices.step = 1;
    indices.count = steps.countInput.value;
    gaps.left = steps.countInput.value;
    gaps.right = 1;
    fractions.items = steps.indices.values;
    fractions.method = bind(Collections.Math.FractionAtIndex, gaps.difference);
    positions.items = steps.fractions.results;
    positions.method = bind(Collections.Math.ScaleLengthItem, steps.lengthInput.value);
    factors.items = steps.fractions.results;
    factors.method = bind(Collections.Math.SinusoidalFactorItem, steps.variationInput.value);
    radii.items = steps.factors.results;
    radii.method = bind(Collections.Math.ScaleLengthItem, steps.radiusInput.value);
    pairs.positions = steps.positions.results;
    pairs.radii = steps.radii.results;
    size.items = steps.indices.values;
  }
}

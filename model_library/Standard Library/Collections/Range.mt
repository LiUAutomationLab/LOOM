MT Range {
  descriptor {
    version "0.6"; usage Template;
  }
  naturalLanguage { summary "An MT-authored integer series: start + step * i for each index. Zero step repeats the start value."; }
  methodSignature {
    input Integer start source configuration.start;
    input Integer step source configuration.step;
    input Integer count source configuration.count;
    output List<Integer> values source algorithm.valuesOutput.value;
  }
  configuration {
    parameter Integer start default 0;
    parameter Integer step default 1;
    parameter Integer count domain [0, 4096] default 7;
  }

  algorithm {
    module Collections.Inputs.IntegerInput startInput;
    module Collections.Inputs.IntegerInput stepInput;
    module Collections.Inputs.IntegerInput countInput;
    module Collections.IndexSequence indices;
    module Collections.AffineIntegers series;
    module Collections.Outputs.IntegerListOutput valuesOutput;

    startInput.value = inputs.start;
    stepInput.value = inputs.step;
    countInput.value = inputs.count;
    indices.count = algorithm.countInput.value;
    series.indices = algorithm.indices.values;
    series.start = algorithm.startInput.value;
    series.step = algorithm.stepInput.value;
    valuesOutput.value = algorithm.series.values;
  }
}

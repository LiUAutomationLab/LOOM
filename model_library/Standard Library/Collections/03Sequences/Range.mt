MT Range {
  descriptor {
    version "0.6"; usage Template;
  }
  about { summary "An MT-authored integer series: start + step * i for each index. Zero step repeats the start value."; useWhen "Use it to generate a list of integers starting at a value, increasing by a step, for a specific count."; }
  outputs {
    output List<Integer> values source steps.valuesOutput.value;
  }
  parameters {
    parameter Integer start default 0;
    parameter Integer step default 1;
    parameter Integer count domain [0, 4096] default 7;
  }

  steps {
    module Collections.Inputs.IntegerInput startInput;
    module Collections.Inputs.IntegerInput stepInput;
    module Collections.Inputs.IntegerInput countInput;
    module Collections.Sequences.IndexSequence indices;
    module Collections.Sequences.AffineIntegers series;
    module Collections.Outputs.IntegerListOutput valuesOutput;

    startInput.value = inputs.start;
    stepInput.value = inputs.step;
    countInput.value = inputs.count;
    indices.count = steps.countInput.value;
    series.indices = steps.indices.values;
    series.start = steps.startInput.value;
    series.step = steps.stepInput.value;
    valuesOutput.value = steps.series.values;
  }
}

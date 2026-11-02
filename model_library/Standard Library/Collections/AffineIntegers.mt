MT AffineIntegers {
  descriptor {
    version "0.6"; usage Template;
  }
  naturalLanguage { summary "Transform each ordered integer index with start + step * index. Zero step repeats start."; }
  methodSignature {
    value List<Integer> indices source configuration.indices;
    value Integer start source configuration.start;
    value Integer step source configuration.step;
    output List<Integer> values source algorithm.valuesOutput.value;
  }
  configuration {

    parameter Integer start default 0;
    parameter Integer step default 1;
    parameter List<Integer> indices required;
  }

  algorithm {
    module Collections.Inputs.IntegerListInput indicesInput;
    module Collections.Inputs.IntegerInput startInput;
    module Collections.Inputs.IntegerInput stepInput;
    module Collections.Outputs.IntegerListOutput valuesOutput;

    indicesInput.value = inputs.indices;
    startInput.value = inputs.start;
    stepInput.value = inputs.step;
    let List<Integer> values = [algorithm.startInput.value + algorithm.stepInput.value * i for i in algorithm.indicesInput.value];
    valuesOutput.value = algorithm.values;
  }
}

MT AffineIntegers {
  descriptor {
    version "0.6"; usage Template;
  }
  about { summary "Transform each ordered integer index with start + step * index. Zero step repeats start."; useWhen "Use it to transform a specific list of integer indices with a start and step, rather than generating a new sequence."; }
  outputs {
    value List<Integer> indices source parameters.indices;
    output List<Integer> values source steps.valuesOutput.value;
  }
  parameters {

    parameter Integer start default 0;
    parameter Integer step default 1;
    parameter List<Integer> indices required;
  }

  steps {
    module Collections.Inputs.IntegerListInput indicesInput;
    module Collections.Inputs.IntegerInput startInput;
    module Collections.Inputs.IntegerInput stepInput;
    module Collections.Outputs.IntegerListOutput valuesOutput;

    indicesInput.value = inputs.indices;
    startInput.value = inputs.start;
    stepInput.value = inputs.step;
    let List<Integer> values = [steps.startInput.value + steps.stepInput.value * i for i in steps.indicesInput.value];
    valuesOutput.value = steps.values;
  }
}

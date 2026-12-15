MT IndexSequence {
  descriptor {
    version "0.6"; usage Template;
  }
  about { summary "Ordered integer indices from zero up to count, excluding count. A negative count is invalid."; useWhen "Use it to generate a simple list of consecutive integers starting at zero, ending before the specified count."; }
  outputs {
    value Integer count source parameters.count;
    output List<Integer> values source steps.valuesOutput.value;
  }
  parameters {
    parameter Integer count domain [0, 4096] default 7;
  }

  steps {
    module Collections.Inputs.IntegerInput countInput;
    module Collections.Outputs.IntegerListOutput valuesOutput;

    countInput.value = inputs.count;
    check greaterOrEqual(steps.countInput.value, 0);
    let List<Integer> values = range(steps.countInput.value);
    valuesOutput.value = steps.values;
  }
}

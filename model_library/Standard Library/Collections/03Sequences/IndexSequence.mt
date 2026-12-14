MT IndexSequence {
  descriptor {
    version "0.6"; usage Template;
  }
  naturalLanguage { summary "Ordered integer indices from zero up to count, excluding count. A negative count is invalid."; useWhen "Use it to generate a simple list of consecutive integers starting at zero, ending before the specified count."; }
  methodSignature {
    value Integer count source configuration.count;
    output List<Integer> values source algorithm.valuesOutput.value;
  }
  configuration {
    parameter Integer count domain [0, 4096] default 7;
  }

  algorithm {
    module Collections.Inputs.IntegerInput countInput;
    module Collections.Outputs.IntegerListOutput valuesOutput;

    countInput.value = inputs.count;
    check greaterOrEqual(algorithm.countInput.value, 0);
    let List<Integer> values = range(algorithm.countInput.value);
    valuesOutput.value = algorithm.values;
  }
}

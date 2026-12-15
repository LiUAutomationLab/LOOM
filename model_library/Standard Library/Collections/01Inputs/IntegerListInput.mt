MT IntegerListInput {
  descriptor {
    version "0.6"; usage Template; role ParameterInput;
  }
  about { summary "Expose an explicitly bound ordered Integer list as an input component. Order and values pass through unchanged."; useWhen "Use it to expose a specific ordered list of integers as an input, for a single integer use IntegerInput."; }
  outputs {
    value List<Integer> value source parameters.value;
    output List<Integer> value source steps.bound;
  }
  parameters { parameter List<Integer> value default []; }
  steps {
    let List<Integer> bound = inputs.value;
  }
}

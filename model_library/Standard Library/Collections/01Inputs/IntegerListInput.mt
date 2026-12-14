MT IntegerListInput {
  descriptor {
    version "0.6"; usage Template; role ParameterInput;
  }
  naturalLanguage { summary "Expose an explicitly bound ordered Integer list as an input component. Order and values pass through unchanged."; useWhen "Use it to expose a specific ordered list of integers as an input, for a single integer use IntegerInput."; }
  methodSignature {
    value List<Integer> value source configuration.value;
    output List<Integer> value source algorithm.bound;
  }
  configuration { parameter List<Integer> value default []; }
  algorithm {
    let List<Integer> bound = inputs.value;
  }
}

MT IntegerListOutput {
  descriptor {
    version "0.6"; usage Template;
  }
  naturalLanguage { summary "Expose an explicitly bound ordered Integer list as an output component. Order and values pass through unchanged."; useWhen "Use it to expose an ordered list of integers as an output component, for a list of profiles use ProfileListOutput."; }
  methodSignature {
    value List<Integer> value source configuration.value;
    output List<Integer> value source algorithm.bound;
  }
  configuration { parameter List<Integer> value default []; }
  algorithm {
    let List<Integer> bound = inputs.value;
  }
}

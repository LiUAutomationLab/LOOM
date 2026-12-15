MT IntegerListOutput {
  descriptor {
    version "0.6"; usage Template;
  }
  about { summary "Expose an explicitly bound ordered Integer list as an output component. Order and values pass through unchanged."; useWhen "Use it to expose an ordered list of integers as an output component, for a list of profiles use ProfileListOutput."; }
  outputs {
    value List<Integer> value source parameters.value;
    output List<Integer> value source steps.bound;
  }
  parameters { parameter List<Integer> value default []; }
  steps {
    let List<Integer> bound = inputs.value;
  }
}

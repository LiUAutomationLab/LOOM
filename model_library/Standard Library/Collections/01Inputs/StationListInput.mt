MT StationListInput {
  descriptor {
    version "0.6"; usage Template; role ParameterInput;
  }
  about { summary "Expose an explicitly bound ordered Station list as an input component. Order and records pass through unchanged."; useWhen "Use it to pass a pre-defined list of Station objects into a composition, rather than a generic list."; }
  outputs {
    value List<Station> value source parameters.value;
    output List<Station> value source steps.bound;
  }
  parameters { parameter List<Station> value default []; }
  steps {
    let List<Station> bound = inputs.value;
  }
}

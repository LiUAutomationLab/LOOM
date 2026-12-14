MT StationListInput {
  descriptor {
    version "0.6"; usage Template; role ParameterInput;
  }
  naturalLanguage { summary "Expose an explicitly bound ordered Station list as an input component. Order and records pass through unchanged."; useWhen "Use it to pass a pre-defined list of Station objects into a composition, rather than a generic list."; }
  methodSignature {
    value List<Station> value source configuration.value;
    output List<Station> value source algorithm.bound;
  }
  configuration { parameter List<Station> value default []; }
  algorithm {
    let List<Station> bound = inputs.value;
  }
}

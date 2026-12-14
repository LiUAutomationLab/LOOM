MT ListInput<T> {
  descriptor {
    version "0.7"; usage Template; role ParameterInput;
  }
  naturalLanguage { summary "Expose an explicitly typed ordered input list without changing its items."; }
  methodSignature {
    value List<T> value source configuration.value;
    output List<T> value source algorithm.bound;
  }
  configuration { parameter List<T> value default []; }
  algorithm {
    let List<T> bound = inputs.value;
  }
}

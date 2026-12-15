MT ListInput<T> {
  descriptor {
    version "0.7"; usage Template; role ParameterInput;
  }
  about { summary "Expose an explicitly typed ordered input list without changing its items."; }
  outputs {
    value List<T> value source parameters.value;
    output List<T> value source steps.bound;
  }
  parameters { parameter List<T> value default []; }
  steps {
    let List<T> bound = inputs.value;
  }
}

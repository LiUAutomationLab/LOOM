MT ListOutput<T> {
  descriptor {
    version "0.7"; usage Template;
  }
  about { summary "Expose an explicitly typed ordered output list without changing its items."; }
  outputs {
    value List<T> value source parameters.value;
    output List<T> value source steps.bound;
  }
  parameters { parameter List<T> value default []; }
  steps {
    let List<T> bound = inputs.value;
  }
}

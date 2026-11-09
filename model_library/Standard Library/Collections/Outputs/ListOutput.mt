MT ListOutput<T> {
  descriptor {
    version "0.7"; usage Template;
  }
  naturalLanguage { summary "Expose an explicitly typed ordered output list without changing its items."; }
  methodSignature {
    input List<T> value source configuration.value;
    output List<T> value source algorithm.bound;
  }
  configuration { parameter List<T> value default []; }
  algorithm {
    let List<T> bound = inputs.value;
  }
}

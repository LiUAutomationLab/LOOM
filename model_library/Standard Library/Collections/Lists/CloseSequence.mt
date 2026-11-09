MT CloseSequence<T> {
  descriptor {
    version "0.12"; usage Template;
  }
  naturalLanguage { summary "Append the first item once. Empty input remains empty. This does not infer geometric closure."; }
  methodSignature {
    input List<T> items source configuration.items;
    output List<T> results source algorithm.results;
  }
  configuration {
    parameter List<T> items required;
  }
  algorithm {
    let List<T> results = inputs.items;
    if count(inputs.items) > 0 {
      append inputs.items[0] to results;
    }
  }

}


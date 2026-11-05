MT ItemAt<T> {
  descriptor {
    version "0.12"; usage Template;
  }
  naturalLanguage { summary "Strict zero-based indexing. No wrapping or repeat-last."; }
  methodSignature {
    input List<T> items source configuration.items;
    input Integer index source configuration.index;
    output T item source algorithm.item;
  }
  configuration {
    parameter List<T> items required;
    parameter Integer index required;
  }
  algorithm {
    let T item = inputs.items[inputs.index];
  }

}


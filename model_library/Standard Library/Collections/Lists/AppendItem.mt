MT AppendItem<T> {
  descriptor {
    version "0.12"; usage Template;
  }
  naturalLanguage { summary "Return a copied ordered list with one appended item; caller input is immutable."; }
  methodSignature {
    value List<T> items source configuration.items;
    value T item source configuration.item;
    output List<T> results source algorithm.results;
  }
  configuration {
    parameter List<T> items required;
    parameter T item required;
  }
  algorithm {
    let List<T> results = inputs.items;
    append inputs.item to results;
  }

}


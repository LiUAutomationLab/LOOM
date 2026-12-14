MT AppendItem<T> {
  descriptor {
    version "0.12"; usage Template;
  }
  naturalLanguage { summary "Return a copied ordered list with one appended item; caller input is immutable."; useWhen "Use it to add one item to the end of an existing list, returning a new list while keeping the original unchanged."; }
  methodSignature {
    values configuration;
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


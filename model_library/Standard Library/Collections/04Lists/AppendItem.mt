MT AppendItem<T> {
  descriptor {
    version "0.12"; usage Template;
  }
  about { summary "Return a copied ordered list with one appended item; caller input is immutable."; useWhen "Use it to add one item to the end of an existing list, returning a new list while keeping the original unchanged."; }
  outputs {
    output List<T> results source steps.results;
  }
  parameters {
    parameter List<T> items required;
    parameter T item required;
  }
  steps {
    let List<T> results = inputs.items;
    append inputs.item to results;
  }

}


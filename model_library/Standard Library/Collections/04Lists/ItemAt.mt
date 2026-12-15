MT ItemAt<T> {
  descriptor {
    version "0.12"; usage Template;
  }
  about { summary "The item at one position of a list, counting from zero; fails when the position is outside the list instead of guessing."; useWhen "Pick it to get the single item at a specific zero-based index from a list."; }
  outputs {
    output T item source steps.item;
  }
  parameters {
    parameter List<T> items required;
    parameter Integer index required;
  }
  steps {
    let T item = inputs.items[inputs.index];
  }

}


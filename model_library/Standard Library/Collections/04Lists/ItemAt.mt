MT ItemAt<T> {
  descriptor {
    version "0.12"; usage Template;
  }
  naturalLanguage { summary "The item at one position of a list, counting from zero; fails when the position is outside the list instead of guessing."; useWhen "Pick it to get the single item at a specific zero-based index from a list."; }
  methodSignature {
    values configuration;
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


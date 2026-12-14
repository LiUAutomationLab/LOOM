MT Flatten<T> {
  descriptor { usage Template; }
  naturalLanguage { summary "Explicitly concatenate one level of ordered rows. No automatic flattening occurs on a connection."; useWhen "Use it to merge a list of ordered rows into one flat list, removing one level of nesting."; }
  methodSignature {
    value List<List<T>> rows source configuration.rows;
    output List<T> items source algorithm.items;
  }
  configuration {
    parameter List<List<T>> rows required;
  }
  algorithm {
    let List<T> items = [];
    for each row in inputs.rows {
      for each item in row { append item to items; }
    }
  }
}

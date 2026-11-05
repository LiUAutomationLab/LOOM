MT Loop<T, R> {
  descriptor { version "1.0"; usage Template; }
  naturalLanguage { summary "Call a selected MT once per ordered item and collect its results. The ordered traversal is implemented explicitly in this MT."; }
  methodSignature {
    input List<T> items source configuration.items;
    static Method<T, R> method source configuration.method;
    output List<R> results source algorithm.resultsOutput.value;
  }
  configuration {
    parameter List<T> items default [];
    parameter Method<T, R> method required;
  }
  algorithm {
    module Collections.Inputs.ListInput<T> itemsInput;
    itemsInput.value = inputs.items;

    // Start with an empty list, then process each item in its original order.
    let List<R> results = [];
    for each item in algorithm.itemsInput.value {
      let R result = invoke(inputs.method, item);
      append result to results;
    }

    module Collections.Outputs.ListOutput<R> resultsOutput;
    resultsOutput.value = algorithm.results;
  }
}

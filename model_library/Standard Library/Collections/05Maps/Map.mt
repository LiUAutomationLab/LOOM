MT Map<T, R> {
  descriptor {
    version "0.9"; usage Template;
  }
  naturalLanguage { summary "Call the selected MT once per ordered item and append its result to the output list."; useWhen "Apply one method to every item in a list to produce a new list of results."; }
  methodSignature {
    value List<T> items source configuration.items;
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

    // Start with an empty output list.
    let List<R> results = [];
    // Process the input items in their original order.
    for each item in algorithm.itemsInput.value {
      let R result = invoke(inputs.method, item);
      append result to results;
    }

    module Collections.Outputs.ListOutput<R> resultsOutput;


    resultsOutput.value = algorithm.results;

  }
}

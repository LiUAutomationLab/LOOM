MT Map<T,R> {
  descriptor { version "0.16"; usage Template; execution Ordered; }
  methodSignature {
    value List<T> items source configuration.items;
    static Method<T,R> method source configuration.method;
    output List<R> results source algorithm.results;
  }
  configuration {
    parameter List<T> items default [];
    parameter Method<T,R> method required;
  }
  algorithm {
    let List<R> results = [];
    for each item in inputs.items {
      let R result = invoke(inputs.method,item);
      append result to results;
    }
  }
}

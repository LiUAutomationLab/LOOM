MT ConsecutivePairs<T> {
  descriptor {
    version "0.13"; usage Template;
  }
  naturalLanguage { summary "Ordered neighboring pairs. Closed adds the last-to-first pair explicitly; empty and singleton inputs produce no pairs."; }
  methodSignature {
    input List<T> items source configuration.items;
    input Boolean closed source configuration.closed;
    output List<T> first source algorithm.first;
    output List<T> second source algorithm.second;
  }
  configuration {
    parameter List<T> items required;
    parameter Boolean closed default false;
  }
  algorithm {
    let List<T> first = [];
    let List<T> second = [];
    for each index in range(count(inputs.items)) {
      if index + 1 < count(inputs.items) {
        append inputs.items[index] to first;
        append inputs.items[index + 1] to second;
      } else {
        if inputs.closed and count(inputs.items) > 1 {
          append inputs.items[index] to first;
          append inputs.items[0] to second;
        }
      }
    }
  }

}


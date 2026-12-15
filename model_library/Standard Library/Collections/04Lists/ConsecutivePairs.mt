MT ConsecutivePairs<T> {
  descriptor {
    version "0.13"; usage Template;
  }
  about { summary "Pairs each item with the next one, in order: (a, b), (b, c) ... and, when closed, (last, first). Turns corner points into the segments between them."; useWhen "Use it to pair each item with its successor in a sequence, for example to process edges between consecutive vertices."; }
  outputs {
    output List<T> first source steps.first;
    output List<T> second source steps.second;
  }
  parameters {
    parameter List<T> items required;
    parameter Boolean closed default false;
  }
  steps {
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


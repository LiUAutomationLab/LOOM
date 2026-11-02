MT Dispatch<T> {
  descriptor {
    version "0.12"; usage Template;
  }
  naturalLanguage { summary "Strict equal-length Boolean mask. Stable order and original source indices are exported explicitly."; }
  methodSignature {
    value List<T> items source configuration.items;
    value List<Boolean> mask source configuration.mask;
    output List<T> matched source algorithm.matched;
    output List<T> unmatched source algorithm.unmatched;
    output List<Integer> matchedIndices source algorithm.matchedIndices;
    output List<Integer> unmatchedIndices source algorithm.unmatchedIndices;
  }
  configuration {
    parameter List<T> items required;
    parameter List<Boolean> mask required;
  }
  algorithm {
    check count(inputs.items) == count(inputs.mask);
    let List<T> matched = [];
    let List<T> unmatched = [];
    let List<Integer> matchedIndices = [];
    let List<Integer> unmatchedIndices = [];
    for each index in range(count(inputs.items)) {
      if inputs.mask[index] {
        append inputs.items[index] to matched;
        append index to matchedIndices;
      } else {
        append inputs.items[index] to unmatched;
        append index to unmatchedIndices;
      }
    }
  }

}


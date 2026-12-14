MT Dispatch<T> {
  descriptor {
    version "0.12"; usage Template;
  }
  naturalLanguage { summary "Splits a list in two by a list of true/false values of the same length: the items marked true, the items marked false, and the positions of the true ones."; useWhen "Split a list into two groups using a matching list of true/false values."; }
  methodSignature {
    values configuration;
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


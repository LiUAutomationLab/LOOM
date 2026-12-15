MT Dispatch<T> {
  descriptor {
    version "0.12"; usage Template;
  }
  about { summary "Splits a list in two by a list of true/false values of the same length: the items marked true, the items marked false, and the positions of the true ones."; useWhen "Split a list into two groups using a matching list of true/false values."; }
  outputs {
    output List<T> matched source steps.matched;
    output List<T> unmatched source steps.unmatched;
    output List<Integer> matchedIndices source steps.matchedIndices;
    output List<Integer> unmatchedIndices source steps.unmatchedIndices;
  }
  parameters {
    parameter List<T> items required;
    parameter List<Boolean> mask required;
  }
  steps {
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


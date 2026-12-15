MT Interleave<T> {
  descriptor {
    version "0.12"; usage Template;
  }
  about { summary "Alternate left then right, preserving the remaining tail without padding or repeating."; useWhen "Use it to merge two lists by alternating their items, preserving the tail of the longer list without padding."; }
  outputs {
    output List<T> results source steps.results;
  }
  parameters {
    parameter List<T> left required;
    parameter List<T> right required;
  }
  steps {
    let List<T> results = [];
    let Integer steps =
    if count(inputs.left) > count(inputs.right)
    then count(inputs.left)
    else count(inputs.right);
    for each index in range(steps) {
      if index < count(inputs.left) {
        append inputs.left[index] to results;
      }
      if index < count(inputs.right) {
        append inputs.right[index] to results;
      }
    }
  }

}


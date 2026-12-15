MT ZipStrict<A,B> {
  descriptor {
    version "0.13"; usage Template;
  }
  about { summary "Two typed aligned lists and pair count, with strict equal-length matching. No tuple or flattening."; useWhen "Use it to pair items from two lists by position, requiring both lists to have the exact same length."; }
  outputs {
    output List<A> first source steps.first;
    output List<B> second source steps.second;
    output Integer count source steps.size;
  }
  parameters {
    parameter List<A> left required;
    parameter List<B> right required;
  }
  steps {
    check count(inputs.left) == count(inputs.right);
    let List<A> first = inputs.left;
    let List<B> second = inputs.right;
    let Integer size = count(inputs.left);
  }

}


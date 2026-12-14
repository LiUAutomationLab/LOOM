MT ZipStrict<A,B> {
  descriptor {
    version "0.13"; usage Template;
  }
  naturalLanguage { summary "Two typed aligned lists and pair count, with strict equal-length matching. No tuple or flattening."; useWhen "Use it to pair items from two lists by position, requiring both lists to have the exact same length."; }
  methodSignature {
    values configuration;
    output List<A> first source algorithm.first;
    output List<B> second source algorithm.second;
    output Integer count source algorithm.size;
  }
  configuration {
    parameter List<A> left required;
    parameter List<B> right required;
  }
  algorithm {
    check count(inputs.left) == count(inputs.right);
    let List<A> first = inputs.left;
    let List<B> second = inputs.right;
    let Integer size = count(inputs.left);
  }

}


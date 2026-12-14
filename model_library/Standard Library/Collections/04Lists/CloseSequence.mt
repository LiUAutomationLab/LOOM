MT CloseSequence<T> {
  descriptor {
    version "0.12"; usage Template;
  }
  naturalLanguage { summary "Closes a list into a loop: the same items with the first one added again at the end, so the last item leads back to the first (a closed polygon from its corners)."; useWhen "Use it to make the last item of a list connect back to the first, creating a closed loop."; }
  methodSignature {
    value List<T> items source configuration.items;
    output List<T> results source algorithm.results;
  }
  configuration {
    parameter List<T> items required;
  }
  algorithm {
    let List<T> results = inputs.items;
    if count(inputs.items) > 0 {
      append inputs.items[0] to results;
    }
  }

}


MT CountItems<T> {
  descriptor {
    version "0.8"; usage Template;
  }
  methodSignature {
    value List<T> items source configuration.items;
    output Integer count source algorithm.size;
  }
  configuration { parameter List<T> items default []; }

  algorithm {
    module Collections.Inputs.ListInput<T> itemsInput;

    itemsInput.value = inputs.items;
    let Integer size = count(algorithm.itemsInput.value);
  }
  naturalLanguage {
    summary "Count an ordered typed list without changing its items.";
  }
}

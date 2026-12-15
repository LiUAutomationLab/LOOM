MT CountItems<T> {
  descriptor {
    version "0.8"; usage Template;
  }
  outputs {
    value List<T> items source parameters.items;
    output Integer count source steps.size;
  }
  parameters { parameter List<T> items default []; }

  steps {
    module Collections.Inputs.ListInput<T> itemsInput;

    itemsInput.value = inputs.items;
    let Integer size = count(steps.itemsInput.value);
  }
  about {
    summary "Count an ordered typed list without changing its items.";
  }
}

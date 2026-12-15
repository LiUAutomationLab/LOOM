MT Pack3<T> {
  descriptor {
    version "0.15"; usage Template;
  }
  about { summary "Construct an ordered three-item list of one element type. Preserve first, second, third order and repeated items. Nested list ports are outside the current language contract."; useWhen "Use it to create a new ordered list containing exactly three items of the same type."; }
  outputs {
    output List<T> items source steps.items;
  }
  parameters {
    parameter T first required;
    parameter T second required;
    parameter T third required;
  }
  steps {
    let List<T> items = [
    inputs.first,
    inputs.second,
    inputs.third
    ];
  }
}

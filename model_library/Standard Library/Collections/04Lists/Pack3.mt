MT Pack3<T> {
  descriptor {
    version "0.15"; usage Template;
  }
  naturalLanguage { summary "Construct an ordered three-item list of one element type. Preserve first, second, third order and repeated items. Nested list ports are outside the current language contract."; useWhen "Use it to create a new ordered list containing exactly three items of the same type."; }
  methodSignature {
    values configuration;
    output List<T> items source algorithm.items;
  }
  configuration {
    parameter T first required;
    parameter T second required;
    parameter T third required;
  }
  algorithm {
    let List<T> items = [
    inputs.first,
    inputs.second,
    inputs.third
    ];
  }
}

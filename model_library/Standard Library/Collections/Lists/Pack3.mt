MT Pack3<T> {
  descriptor {
    version "0.15"; usage Template;
  }
  naturalLanguage { summary "Construct an ordered three-item list of one element type. Preserve first, second, third order and repeated items. Nested list ports are outside the current language contract."; }
  methodSignature {
    value T first source configuration.first;
    value T second source configuration.second;
    value T third source configuration.third;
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

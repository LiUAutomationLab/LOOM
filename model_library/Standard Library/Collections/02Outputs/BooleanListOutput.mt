MT BooleanListOutput {
  descriptor {
    version "0.12"; usage Template;
  }
  methodSignature {
    value List<Boolean> value source configuration.value;
    output List<Boolean> value source algorithm.result;
  }
  configuration {
    parameter List<Boolean> value required;
  }
  algorithm {
    let List<Boolean> result = inputs.value;
  }

  naturalLanguage {
    summary "Publish an ordered Boolean list without changing its values."; useWhen "Use it to expose a list of Boolean values as an output without changing their order or contents.";
  }
}


MT BooleanListOutput {
  descriptor {
    version "0.12"; usage Template;
  }
  outputs {
    value List<Boolean> value source parameters.value;
    output List<Boolean> value source steps.result;
  }
  parameters {
    parameter List<Boolean> value required;
  }
  steps {
    let List<Boolean> result = inputs.value;
  }

  about {
    summary "Publish an ordered Boolean list without changing its values."; useWhen "Use it to expose a list of Boolean values as an output without changing their order or contents.";
  }
}


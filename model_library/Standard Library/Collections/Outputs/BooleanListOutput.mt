MT BooleanListOutput {
  descriptor {
    version "0.12"; usage Template;
  }
  methodSignature {
    input List<Boolean> value source configuration.value;
    output List<Boolean> value source algorithm.result;
  }
  configuration {
    parameter List<Boolean> value required;
  }
  algorithm {
    let List<Boolean> result = inputs.value;
  }

  naturalLanguage {
    summary "Publish an ordered Boolean list without changing its values.";
  }
}


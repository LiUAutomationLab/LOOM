MT BooleanListInput {
  descriptor {
    version "0.12"; usage Template; role ParameterInput;
  }
  methodSignature {
    input List<Boolean> value source configuration.value;
    output List<Boolean> value source algorithm.result;
  }
  configuration {
    parameter List<Boolean> value default [];
  }
  algorithm {
    let List<Boolean> result = inputs.value;
  }

  naturalLanguage {
    summary "Expose a configurable ordered Boolean list to a composition.";
  }
}


MT BooleanListInput {
  descriptor {
    version "0.12"; usage Template; role ParameterInput;
  }
  outputs {
    value List<Boolean> value source parameters.value;
    output List<Boolean> value source steps.result;
  }
  parameters {
    parameter List<Boolean> value default [];
  }
  steps {
    let List<Boolean> result = inputs.value;
  }

  about {
    summary "Expose a configurable ordered Boolean list to a composition.";
  }
}


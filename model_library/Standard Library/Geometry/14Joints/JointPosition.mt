MT JointPosition {
  descriptor { version "0.1"; usage Template; }
  about { summary "A named position of the assembly: the joint parameter values, each written as parameter = expression (crank = 30 deg). Capture position writes it from the current values; Revert position sets the parameters back to it. It lives in the MT file, so a position is saved, shared and versioned with the model."; useWhen "Use it to save a specific set of joint parameter values as a named position for later reference."; }
  outputs {
    output String label source steps.label;
    output Integer count source steps.size;
  }
  parameters {
    parameter String name default "Home";
    parameter List<String> values default [];
    parameter List<String> placements default [];
  }
  steps {
    let String label = inputs.name;
    let Integer size = count(inputs.values);
  }
}

MT JointPosition {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "A named position of the assembly: the joint parameter values, each written as parameter = expression (crank = 30 deg). Capture position writes it from the current values; Revert position sets the parameters back to it. It lives in the MT file, so a position is saved, shared and versioned with the model."; useWhen "Use it to save a specific set of joint parameter values as a named position for later reference."; }
  methodSignature {
    values configuration;
    output String label source algorithm.label;
    output Integer count source algorithm.size;
  }
  configuration {
    parameter String name default "Home";
    parameter List<String> values default [];
    parameter List<String> placements default [];
  }
  algorithm {
    let String label = inputs.name;
    let Integer size = count(inputs.values);
  }
}

MT DomainRange {
  descriptor {
    version "0.12"; usage Template;
  }
  about { summary "Divide a numeric domain into steps intervals; include both endpoints, producing steps plus one values."; useWhen "Use it to split a numeric range into equal intervals, including both endpoints, unlike Range which steps integers."; }
  outputs {
    output List<Real> values source steps.values;
  }
  parameters {
    parameter Real start default 0;
    parameter Real end default 1;
    parameter Integer steps default 6;
  }
  steps {
    check inputs.steps > 0 and inputs.steps < 4096;
    let List<Real> values = [];
    for each index in range(inputs.steps + 1) {
      append inputs.start + (inputs.end - inputs.start) * (index / inputs.steps) to values;
    }
  }

}


MT DomainRange {
  descriptor {
    version "0.12"; usage Template;
  }
  naturalLanguage { summary "Divide a numeric domain into steps intervals; include both endpoints, producing steps plus one values."; }
  methodSignature {
    input Real start source configuration.start;
    input Real end source configuration.end;
    input Integer steps source configuration.steps;
    output List<Real> values source algorithm.values;
  }
  configuration {
    parameter Real start default 0;
    parameter Real end default 1;
    parameter Integer steps default 6;
  }
  algorithm {
    check inputs.steps > 0 and inputs.steps < 4096;
    let List<Real> values = [];
    for each index in range(inputs.steps + 1) {
      append inputs.start + (inputs.end - inputs.start) * (index / inputs.steps) to values;
    }
  }

}


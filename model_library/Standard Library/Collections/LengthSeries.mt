MT LengthSeries {
  descriptor { usage Template; }
  naturalLanguage { summary "Generate count ordered lengths from start, advancing by step. Units are preserved and negative steps are allowed."; }
  methodSignature {
    input Length start source configuration.start;
    input Length step source configuration.step;
    input Integer count source configuration.count;
    output List<Length> values source algorithm.values;
  }
  configuration {
    parameter Length start default 0 m;
    parameter Length step default 1 m;
    parameter Integer count domain [0, 4096] default 6;
  }
  algorithm {
    let List<Length> values = [];
    for each index in range(inputs.count) {
      append inputs.start + inputs.step * index to values;
    }
  }
}

MT Range {
  descriptor { version "0.16"; usage Template; execution Dataflow; }
  methodSignature {
    value Integer start source configuration.start;
    value Integer step source configuration.step;
    value Integer count source configuration.count;
    output List<Integer> values source components.series.values;
  }
  configuration {
    parameter Integer start default 0;
    parameter Integer step default 1;
    parameter Integer count domain [0,4096] default 7;
  }
  components {
    module Collections.IndexSequence indices;
    module Collections.AffineIntegers series;
  }
  expressions {
    indices.count = inputs.count;
    series.indices = indices.values;
    series.start = inputs.start;
    series.step = inputs.step;
  }
}

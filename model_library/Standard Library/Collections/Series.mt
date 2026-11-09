MT Series {
  descriptor {
    version "0.12"; usage Template;
  }
  naturalLanguage { summary "Integer start-step-count sequence. Range remains a compatibility name for the existing MT series."; }
  methodSignature {
    input Integer start source configuration.start;
    input Integer step source configuration.step;
    input Integer count source configuration.count;
    output List<Integer> values source algorithm.series.values;
  }
  configuration {
    parameter Integer start default 0;
    parameter Integer step default 1;
    parameter Integer count default 7;
  }

  algorithm {
    module Collections.Range series;

    series.start = inputs.start;
    series.step = inputs.step;
    series.count = inputs.count;
  }

}


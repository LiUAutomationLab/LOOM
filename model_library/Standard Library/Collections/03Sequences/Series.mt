MT Series {
  descriptor {
    version "0.12"; usage Template;
  }
  naturalLanguage { summary "A list of whole numbers from a start, by a step, a given count long (0, 2, 4, 6 ...): counts and indices for patterns and repeats."; useWhen "Use it to generate a list of integers starting at a value, increasing by a step, for a specific count."; }
  methodSignature {
    values configuration;
    output List<Integer> values source algorithm.series.values;
  }
  configuration {
    parameter Integer start default 0;
    parameter Integer step default 1;
    parameter Integer count default 7;
  }

  algorithm {
    module Collections.Sequences.Range series;

    series.start = inputs.start;
    series.step = inputs.step;
    series.count = inputs.count;
  }

}


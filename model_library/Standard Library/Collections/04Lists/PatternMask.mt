MT PatternMask {
  descriptor {
    version "0.13"; usage Template;
  }
  naturalLanguage { summary "Repeat the caller-declared Boolean pattern to exactly count items; no implicit list matching."; useWhen "Use it to repeat a short Boolean pattern to a specific count, without matching an existing list."; }
  methodSignature {
    values configuration;
    output List<Boolean> mask source algorithm.mask;
  }
  configuration {
    parameter Integer count required;
    parameter List<Boolean> pattern required;
  }
  algorithm {
    check inputs.count >= 0 and inputs.count <= 4096;
    check inputs.count == 0 or count(inputs.pattern) > 0;
    let List<Boolean> mask = [];
    for each index in range(inputs.count) {
      append inputs.pattern[index % count(inputs.pattern)] to mask;
    }
  }

}


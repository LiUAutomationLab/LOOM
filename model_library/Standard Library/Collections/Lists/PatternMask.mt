MT PatternMask {
  descriptor {
    version "0.13"; usage Template;
  }
  naturalLanguage { summary "Repeat the caller-declared Boolean pattern to exactly count items; no implicit list matching."; }
  methodSignature {
    value Integer count source configuration.count;
    value List<Boolean> pattern source configuration.pattern;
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


MT Interleave3<T> {
  descriptor {
    version "0.13"; usage Template;
  }
  naturalLanguage { summary "Strict equal-length three-stream interleave; first, second, third in each ordered row."; }
  methodSignature {
    value List<T> first source configuration.first;
    value List<T> second source configuration.second;
    value List<T> third source configuration.third;
    output List<T> results source algorithm.results;
  }
  configuration {
    parameter List<T> first required;
    parameter List<T> second required;
    parameter List<T> third required;
  }
  algorithm {
    check count(inputs.first) == count(inputs.second) and count(inputs.first) == count(inputs.third);
    let List<T> results = [];
    for each index in range(count(inputs.first)) {
      append inputs.first[index] to results;
      append inputs.second[index] to results;
      append inputs.third[index] to results;
    }
  }

}


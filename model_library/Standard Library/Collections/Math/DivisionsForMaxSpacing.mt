MT DivisionsForMaxSpacing {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "Smallest number of equal divisions of a length whose spacing does not exceed a maximum: the ceiling of length / maxSpacing, at least one."; }
  methodSignature {
    input Length length source configuration.length;
    input Length maxSpacing source configuration.maxSpacing;
    input Integer maxDivisions source configuration.maxDivisions;
    output Integer divisions source algorithm.divisions;
    output Length spacing source algorithm.spacing;
  }
  configuration {
    parameter Length length domain [0.000001 m,10000 m] default 1 m;
    parameter Length maxSpacing domain [0.000001 m,10000 m] default 0.5 m;
    parameter Integer maxDivisions domain [1,128] default 64;
  }
  algorithm {
    check inputs.maxDivisions * inputs.maxSpacing >= inputs.length;
    let List<Integer> needed = [];
    for each k in range(inputs.maxDivisions) {
      if k * inputs.maxSpacing < inputs.length {
        append k to needed;
      }
    }
    let Integer divisions = count(needed);
    let Length spacing = inputs.length / divisions;
  }
}

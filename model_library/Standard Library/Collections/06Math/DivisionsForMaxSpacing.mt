MT DivisionsForMaxSpacing {
  descriptor { version "0.1"; usage Template; }
  about { summary "Smallest number of equal divisions of a length whose spacing does not exceed a maximum: the ceiling of length / maxSpacing, at least one."; useWhen "Use it to find the minimum number of equal segments needed to keep spacing under a limit."; }
  outputs {
    output Integer divisions source steps.divisions;
    output Length spacing source steps.spacing;
  }
  parameters {
    parameter Length length domain [0.000001 m,10000 m] default 1 m;
    parameter Length maxSpacing domain [0.000001 m,10000 m] default 0.5 m;
    parameter Integer maxDivisions domain [1,128] default 64;
  }
  steps {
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

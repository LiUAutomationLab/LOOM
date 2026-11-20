MT AircraftLayout {
  descriptor { usage Template; }
  naturalLanguage { summary "Small shared proportions: total span includes the selected body footprint, and rib thickness scales with aircraft length."; }
  methodSignature {
    input Length span source configuration.span;
    input List<PlanarFrame> roots source configuration.roots;
    input Length length source configuration.length;
    output Length semiSpan source algorithm.semiSpan;
    output Length ribThickness source algorithm.ribThickness;
  }
  configuration {
    parameter Length span domain [5 m, 100 m] default 32 m;
    parameter List<PlanarFrame> roots required;
    parameter Length length domain [5 m, 80 m] default 24 m;
  }
  algorithm {
    check count(inputs.roots) == 2;
    let Length semiSpan = inputs.span / 2 + inputs.roots[0].origin.coordinates[1];
    check semiSpan >= 0.5 m;
    let Length ribThickness = 0.00125 * inputs.length;
  }
}

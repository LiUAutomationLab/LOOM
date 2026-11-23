MT FramedFixtureBase {
  descriptor { usage Template; }
  naturalLanguage { summary "Tooling deck with three supporting crossbeams. Deck retains a continuous mounting surface."; }
  methodSignature {
    implements Geometry.Fixtures.Interfaces.FixtureBaseConstructor {
      minimum source configuration.minimum;
      maximum source configuration.maximum;
      top source configuration.top;
      solids source algorithm.solids;
    }
  }
  configuration {
    parameter Point minimum required;
    parameter Point maximum required;
    parameter Length top default 30 mm;
  }
  algorithm {
    module Geometry.Fixtures.Bases.FixtureBase deck;
    deck.minimum = inputs.minimum; deck.maximum = inputs.maximum; deck.top = inputs.top;
    let List<Length> a = inputs.minimum.coordinates; let List<Length> b = inputs.maximum.coordinates;
    let List<Solid> solids = deck.solids;
    for each fraction in [0.12,0.5,0.88] {
      module Geometry.Solids.BoxSolid beam;
      beam.minimum = {coordinates: [a[0] + fraction * (b[0] - a[0]) - 30 mm,a[1],-100 mm]};
      beam.maximum = {coordinates: [a[0] + fraction * (b[0] - a[0]) + 30 mm,b[1],0 m]};
      append beam.solid to solids;
    }
  }
}

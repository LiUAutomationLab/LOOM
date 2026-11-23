MT FixtureBase {
  descriptor { usage Template; }
  naturalLanguage { summary "Replaceable solid tooling plate sized by caller bounds, with its upper face at top."; }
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
    let List<Length> a = inputs.minimum.coordinates;
    let List<Length> b = inputs.maximum.coordinates;
    check inputs.top >= 25 mm;
    module Geometry.Solids.BoxSolid plate;
    plate.minimum = {coordinates: [a[0],a[1],0 m]}; plate.maximum = {coordinates: [b[0],b[1],inputs.top]};
    let List<Solid> solids = [plate.solid];
  }
}

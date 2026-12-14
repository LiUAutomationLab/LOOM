MT ChainLinks {
  descriptor { generatedBy "tools/models/gen_bicycle.py"; version "0.1"; usage Template; }
  naturalLanguage { summary "A slice of a bicycle chain: `pairs` inner/outer link pairs starting at pair `firstPair` of the pin list. Each pair is two ChainPitch instances (inner plates, then outer plates). The chain is split into several slices so no single evaluation exceeds the step budget."; }
  methodSignature {
    values configuration;
    output List<Solid> parts source algorithm.parts;
  }
  configuration {
    parameter List<Point> pins required;
    parameter Integer firstPair default 0;
    parameter Integer pairs domain [1,60] default 14;
    parameter Length cy default 0.0473 m;
  }
  algorithm {
    let List<Solid> parts = [];
    for each m in range(inputs.pairs) {
      module Bicycle.library.ChainPitch innerLink;
      module Bicycle.library.ChainPitch outerLink;
      innerLink.p = inputs.pins[2 * (inputs.firstPair + m)]; innerLink.q = inputs.pins[2 * (inputs.firstPair + m) + 1];
      innerLink.cy = inputs.cy; innerLink.plateOffset = 0.00119 m;
      outerLink.p = inputs.pins[2 * (inputs.firstPair + m) + 1];
      outerLink.q = inputs.pins[2 * (inputs.firstPair + m) + 2];
      outerLink.cy = inputs.cy; outerLink.plateOffset = 0.00205 m;
      for each piece in innerLink.parts { append piece to parts; }
      for each piece in outerLink.parts { append piece to parts; }
    }
  }
}

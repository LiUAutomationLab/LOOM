MT HexKeySet {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "Five hex keys (8, 6, 5, 4 and 3 mm) lying flat and nested inside each other like chevrons, the largest outermost with its long arm on the line y = 0 from the origin along +X and every short arm pointing to +Y. One HexKey per size, made in a loop over lists of sizes, arm lengths and offsets. About 105 x 55 mm."; }
  methodSignature {
    output List<Solid> keys source algorithm.keys;
  }
  configuration {
  }
  algorithm {
    let List<Length> sizes = [8 mm, 6 mm, 5 mm, 4 mm, 3 mm];
    let List<Length> longArms = [100 mm, 89 mm, 80 mm, 72 mm, 65 mm];
    let List<Length> shortArms = [36 mm, 32 mm, 28 mm, 25 mm, 20 mm];
    let List<Length> offsets = [0 mm, 9.5 mm, 17.5 mm, 24.5 mm, 30.5 mm];
    let List<Solid> keys = [];
    for each i in range(5) {
      module ToolBox.library.HexKey key;
      key.size = sizes[i]; key.longArm = longArms[i]; key.shortArm = shortArms[i];
      module Geometry.Operations.TranslateSolid nested;
      nested.solid = key.solid;
      nested.dy = offsets[i];
      append nested.solid to keys;
    }
  }
}

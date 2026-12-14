MT FuselageFrames {
  descriptor { usage Template; }
  naturalLanguage { summary "Perimeter frames over the supplied interval: intersect the actual body with each thin slab and remove its inset core. Preserve separate frame pieces in branched aft bays rather than truncating the frame range."; }
  methodSignature {
    input Solid body source configuration.body;
    input Solid innerSolid source configuration.innerSolid;
    input List<Length> interval source configuration.interval;
    input Length pitch source configuration.pitch;
    input Length thickness source configuration.thickness;
    output List<Solid> solids source algorithm.solids;
  }
  configuration {
    parameter Solid body required;
    parameter Solid innerSolid required;
    parameter List<Length> interval required;
    parameter Length pitch domain [0.3 m, 5 m] default 1 m;
    parameter Length thickness domain [0.005 m, 0.1 m] default 0.018 m;
  }
  algorithm {
    check count(inputs.interval) == 2 and inputs.interval[1] > inputs.interval[0];
    check inputs.interval[0] + 128 * inputs.pitch >= inputs.interval[1];
    let List<Solid> solids = [];
    module Geometry.Solids.SolidBounds bounds;
    bounds.solid = inputs.body;
    for each i in range(128) {
      let Length x = inputs.interval[0] + (i + 0.5) * inputs.pitch;
      if x < inputs.interval[1] {
        module Geometry.Solids.BoxSolid slab;
        slab.minimum = {coordinates: [x - inputs.thickness / 2,bounds.minimum.coordinates[1] - 1 mm,bounds.minimum.coordinates[2] - 1 mm]};
        slab.maximum = {coordinates: [x + inputs.thickness / 2,bounds.maximum.coordinates[1] + 1 mm,bounds.maximum.coordinates[2] + 1 mm]};
        module Geometry.Boolean.BooleanIntersectionParts slices;
        slices.target = inputs.body; slices.tool = slab.solid;
        let List<Solid> stationPieces = [];
        for each slice in slices.solids {
          module Geometry.Boolean.BooleanDifferenceParts ring;
          ring.target = slice; ring.tool = inputs.innerSolid;
          for each piece in ring.solids { append piece to stationPieces; }
        }
        for each piece in range(count(stationPieces)) {
          append labelGeometry(stationPieces[piece],indexedName("frame_", i + 1) + (if count(stationPieces) == 1 then "" else indexedName("/piece_",piece + 1))) to solids;
        }
      }
    }
  }
}

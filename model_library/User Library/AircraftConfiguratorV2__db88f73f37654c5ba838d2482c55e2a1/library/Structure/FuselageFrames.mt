MT FuselageFrames {
  descriptor { usage Template; }
  naturalLanguage { summary "Perimeter ring frames: slice the actual fuselage and remove its matching inset core. Frame depth follows the body contour instead of using a small circular hole."; }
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
    for each i in range(128) {
      let Length x = inputs.interval[0] + (i + 0.5) * inputs.pitch;
      if x < inputs.interval[1] {
        let PlanarFrame frame = {origin: {coordinates: [x, 0 m, 0 m]}, heading: 90 deg};
        module Geometry.Solids.SliceAtPlanarFrame slice;
        slice.solid = inputs.body; slice.frame = frame; slice.thickness = inputs.thickness;
        module Geometry.Boolean.BooleanDifference ring;
        ring.target = slice.solid; ring.tool = inputs.innerSolid;
        append labelGeometry(ring.solid, indexedName("frame_", i + 1)) to solids;
      }
    }
  }
}

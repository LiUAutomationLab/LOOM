MT RingFrame {
  descriptor { usage Template; }
  naturalLanguage { summary "A hollow ring frame at a station of the fuselage. Its outside is the skin between the frame's front and back face; a bore, depth smaller and twice as long, is cut out of it. SkinAt reads the skin, RoundSection makes the circles, LoftSolid the two bodies and BooleanDifference the cut."; }
  methodSignature {
    value List<Length> positions source configuration.positions;
    value List<Length> radii source configuration.radii;
    value List<Length> heights source configuration.heights;
    value Length station source configuration.station;
    value Length thickness source configuration.thickness;
    value Length depth source configuration.depth;
    output Solid solid source algorithm.ring.solid;
  }
  configuration {
    parameter List<Length> positions default [0 m, 2.5 m, 8 m, 12 m];
    parameter List<Length> radii default [0.25 m, 1 m, 1 m, 0.2 m];
    parameter List<Length> heights default [0 m, 0 m, 0 m, 0.6 m];
    parameter Length station default 6 m;
    parameter Length thickness domain [0.001 m, 1 m] default 0.04 m;
    parameter Length depth domain [0.001 m, 1 m] default 0.08 m;
  }
  algorithm {
    let List<Profile> outside = [];
    let List<Profile> inside = [];

    // The front (k = 0) and the back (k = 1) of the frame.
    for each k in range(2) {
      let Real side = k - 0.5;

      // The body: the fuselage section at this face of the frame.
      module FuselageTutorial.SkinAt face;
      face.positions = inputs.positions;
      face.radii = inputs.radii;
      face.heights = inputs.heights;
      face.station = inputs.station + side * inputs.thickness;
      module FuselageTutorial.RoundSection outer;
      outer.x = inputs.station + side * inputs.thickness;
      outer.radius = face.radius;
      outer.height = face.height;
      append outer.profile to outside;

      // The bore: depth smaller, and reaching twice as far, so the cut
      // goes right through the body.
      module FuselageTutorial.SkinAt beyond;
      beyond.positions = inputs.positions;
      beyond.radii = inputs.radii;
      beyond.heights = inputs.heights;
      beyond.station = inputs.station + 2 * side * inputs.thickness;
      module FuselageTutorial.RoundSection inner;
      inner.x = inputs.station + 2 * side * inputs.thickness;
      inner.radius = beyond.radius - inputs.depth;
      inner.height = beyond.height;
      append inner.profile to inside;
    }

    module Geometry.Solids.LoftSolid body;
    body.profiles = outside;
    module Geometry.Solids.LoftSolid bore;
    bore.profiles = inside;
    module Geometry.Boolean.BooleanDifference ring;
    ring.target = body.solid;
    ring.tool = bore.solid;
  }
}

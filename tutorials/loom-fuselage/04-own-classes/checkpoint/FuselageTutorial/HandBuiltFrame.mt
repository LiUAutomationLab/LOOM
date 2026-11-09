MT HandBuiltFrame {
  descriptor { usage Template; }
  naturalLanguage { summary "A hollow ring frame at station, built face by face (the principle behind BandFrame). At its front and back faces it takes the fuselage section (SkinAt) and an inner section depth smaller (CircleSection). Ruled faces from outer to inner make the flat faces of the ring, ruled faces from front to back make its rims, and ClosedSurfaceSolid sews the eight faces into one solid."; }
  methodSignature {
    input List<Length> positions source configuration.positions;
    input List<Length> radii source configuration.radii;
    input List<Length> heights source configuration.heights;
    input Length station source configuration.station;
    input Length thickness source configuration.thickness;
    input Length depth source configuration.depth;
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
    let List<Surface> faces = [];
    let List<List<SplineCurve>> rims = [];

    // Front face (k = 0) and back face (k = 1).
    for each k in range(2) {
      let Length x = inputs.station + (k - 0.5) * inputs.thickness;
      module FuselageTutorial.SkinAt section;
      section.positions = inputs.positions;
      section.radii = inputs.radii;
      section.heights = inputs.heights;
      section.station = x;
      check inputs.depth < section.radius;

      module FuselageTutorial.CircleSection outer;
      outer.x = x;
      outer.radius = section.radius;
      outer.height = section.height;
      module FuselageTutorial.CircleSection inner;
      inner.x = x;
      inner.radius = section.radius - inputs.depth;
      inner.height = section.height;

      // The flat face: a ruled face from the outer to the inner section,
      // one over the top and one under the bottom.
      module Geometry.Surfaces.RuledSplineSurface upperFace;
      upperFace.first = outer.upper;
      upperFace.second = inner.upper;
      module Geometry.Surfaces.RuledSplineSurface lowerFace;
      lowerFace.first = outer.lower;
      lowerFace.second = inner.lower;
      append upperFace.surface to faces;
      append lowerFace.surface to faces;

      append [outer.upper, outer.lower, inner.upper, inner.lower] to rims;
    }

    // The rims: a ruled face from the front to the back for each of the four
    // curves (outer and inner, upper and lower).
    for each j in range(4) {
      module Geometry.Surfaces.RuledSplineSurface rim;
      rim.first = rims[0][j];
      rim.second = rims[1][j];
      append rim.surface to faces;
    }

    module Geometry.Solids.ClosedSurfaceSolid ring;
    ring.surfaces = faces;
  }
}

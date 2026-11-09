MT BandFrame {
  descriptor { usage Template; }
  naturalLanguage { summary "A hollow ring frame at station: the band of skin from station - thickness / 2 to station + thickness / 2, thickened inward by depth with ThickenSurface. Its outside is the skin itself, from the nose to the tail. HandBuiltFrame makes the same ring face by face."; }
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
    // The skin at the front face (k = 0) and the back face (k = 1).
    let List<List<SplineCurve>> edges = [];
    for each k in range(2) {
      let Length x = inputs.station + (k - 0.5) * inputs.thickness;
      module FuselageTutorial.SkinAt section;
      section.positions = inputs.positions;
      section.radii = inputs.radii;
      section.heights = inputs.heights;
      section.station = x;
      check inputs.depth < section.radius;
      module FuselageTutorial.CircleSection skin;
      skin.x = x;
      skin.radius = section.radius;
      skin.height = section.height;
      append [skin.upper, skin.lower] to edges;
    }

    // The band of skin under which the frame sits: front to back,
    // over the top and under the bottom.
    module Geometry.Surfaces.RuledSplineSurface top;
    top.first = edges[0][0];
    top.second = edges[1][0];
    module Geometry.Surfaces.RuledSplineSurface bottom;
    bottom.first = edges[0][1];
    bottom.second = edges[1][1];

    // Grow the band inward, towards the centre of the section.
    module FuselageTutorial.SkinAt middle;
    middle.positions = inputs.positions;
    middle.radii = inputs.radii;
    middle.heights = inputs.heights;
    middle.station = inputs.station;
    module Geometry.Points.PointXYZ centre;
    centre.x = inputs.station;
    centre.z = middle.height;
    module Geometry.Solids.ThickenSurface ring;
    ring.surfaces = [top.surface, bottom.surface];
    ring.thickness = inputs.depth;
    ring.towardPoint = centre.point;
  }
}

MT OffsetTriangles {
  descriptor { usage Template; }
  naturalLanguage { summary "Construct a native triangular face between each paired point and a vertically offset copy of the second. Address rows are retained as iteration provenance."; useWhen "Use it to build triangular panels between paired points and their vertical offsets, such as for a faceted surface."; }
  methodSignature {
    values configuration;
    output List<Surface> panels source algorithm.panels;
  }
  configuration {
    parameter List<Point> first required;
    parameter List<Point> second required;
    parameter List<List<Integer>> addresses required;
    parameter Length offset default 0.25 m;
  }
  algorithm {
    check count(inputs.first) == count(inputs.second);
    check count(inputs.first) == count(inputs.addresses);
    let List<Surface> panels = [];
    for each address in inputs.addresses {
      let Integer index = count(panels);

      module Geometry.Points.PointOffset raised;
      module Geometry.Profiles.ClosedPolygonProfile boundary;
      module Geometry.Surfaces.PlanarFace face;

      raised.referencePoint = inputs.second[index];
      raised.dz = inputs.offset;
      boundary.points = [inputs.first[index],inputs.second[index],raised.point];
      face.profile = boundary.profile;
      append face.surface to panels;
    }
  }
}

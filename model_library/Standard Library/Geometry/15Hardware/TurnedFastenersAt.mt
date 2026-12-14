MT TurnedFastenersAt {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "The same turned fastener (see Turned fastener) at a list of places, each with its own direction: xs, ys, zs are where each starts and dxs, dys, dzs the way each runs (the same number of each). A product's fasteners lean with the skin they go through, so they come as one place and one direction per fastener, in six short lists: a type is its outline once, a fastener is a row."; }
  methodSignature {
    values configuration;
    output List<Solid> parts source algorithm.parts;
  }
  configuration {
    parameter List<Length> xs required;
    parameter List<Length> ys required;
    parameter List<Length> zs required;
    parameter List<Real> dxs default [];
    parameter List<Real> dys default [];
    parameter List<Real> dzs default [];
    parameter List<Length> levels default [0 mm, 1 mm, 6 mm];
    parameter List<Length> radii default [3 mm, 2 mm, 2 mm];
    parameter Length bore domain [0 m,0.05 m] default 0 mm;
    parameter List<Length> innerLevels default [];
    parameter List<Length> innerRadii default [];
  }
  algorithm {
    let List<Solid> parts = [];
    for each i in range(count(inputs.xs)) {
      module Geometry.Points.PointXYZ spot;
      spot.x = inputs.xs[i];
      spot.y = inputs.ys[i];
      spot.z = inputs.zs[i];
      module Geometry.Hardware.TurnedFastener item;
      item.at = spot.point;
      item.dx = inputs.dxs[i];
      item.dy = inputs.dys[i];
      item.dz = inputs.dzs[i];
      item.levels = inputs.levels;
      item.radii = inputs.radii;
      item.bore = inputs.bore;
      item.innerLevels = inputs.innerLevels;
      item.innerRadii = inputs.innerRadii;
      append item.solid to parts;
    }
  }
}

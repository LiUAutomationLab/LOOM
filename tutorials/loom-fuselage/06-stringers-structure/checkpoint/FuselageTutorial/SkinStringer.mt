MT SkinStringer {
  descriptor { usage Template; }
  naturalLanguage { summary "A stringer from the nose to the tail at angle around the X axis: a strip of skin of the same angular width at every section, thickened inward by depth with ThickenSurface. The strip is width wide at the cabin radius (radii[1]) and narrower where the body is smaller. Angles as for ArcCurve: 0 deg is the right side (+Y), 90 deg the top."; }
  methodSignature {
    input List<Length> positions source configuration.positions;
    input List<Length> radii source configuration.radii;
    input List<Length> heights source configuration.heights;
    input Angle angle source configuration.angle;
    input Length depth source configuration.depth;
    input Length width source configuration.width;
    output Solid solid source algorithm.stringer.solid;
  }
  configuration {
    parameter List<Length> positions default [0 m, 2.5 m, 8 m, 12 m];
    parameter List<Length> radii default [0.25 m, 1 m, 1 m, 0.2 m];
    parameter List<Length> heights default [0 m, 0 m, 0 m, 0.6 m];
    parameter Angle angle domain [0 deg, 360 deg] default 90 deg;
    parameter Length depth domain [0.001 m, 1 m] default 0.05 m;
    parameter Length width domain [0.001 m, 1 m] default 0.03 m;
  }
  algorithm {
    // Half the strip's angle: an arc of radius r and angle a is r * a long,
    // so width / 2 at the cabin radius is (width / 2) / radius radians.
    let Angle half = inputs.width / 2 / inputs.radii[1] * 1 rad;

    // One arc of skin per section, from angle - half to angle + half.
    let List<SplineCurve> arcs = [];
    for each i in range(count(inputs.positions)) {
      check inputs.depth < inputs.radii[i];
      module Geometry.Points.PointXYZ centre;
      centre.x = inputs.positions[i];
      centre.z = inputs.heights[i];
      module Geometry.Planes.PlaneThroughPointNormal plane;
      plane.point = centre.point;
      plane.nx = 1;
      plane.ny = 0;
      plane.nz = 0;
      module Geometry.Curves.ArcCurve arc;
      arc.centerPoint = centre.point;
      arc.plane = plane.plane;
      arc.radius = inputs.radii[i];
      arc.startAngle = inputs.angle - half;
      arc.endAngle = inputs.angle + half;
      append arc.arc to arcs;
    }

    // The strip: one ruled face between each pair of neighbouring arcs.
    let List<Surface> strip = [];
    for each i in range(count(inputs.positions) - 1) {
      module Geometry.Surfaces.RuledSplineSurface piece;
      piece.first = arcs[i];
      piece.second = arcs[i + 1];
      append piece.surface to strip;
    }

    // Grow it inward, towards a point on the cabin's axis.
    module Geometry.Points.PointXYZ inside;
    inside.x = inputs.positions[1];
    inside.z = inputs.heights[1];
    module Geometry.Solids.ThickenSurface stringer;
    stringer.surfaces = strip;
    stringer.thickness = inputs.depth;
    stringer.towardPoint = inside.point;
  }
}

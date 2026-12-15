MT SkinStringer {
  descriptor { usage Template; }
  about { summary "A stringer from the nose to the tail at an angle around the X axis: a round bar that runs just inside the skin, through one point per fuselage section. Angles are measured in the section plane: 0 deg is the side (+Y), 90 deg the top (+Z)."; }
  outputs {
    value List<Length> positions source parameters.positions;
    value List<Length> radii source parameters.radii;
    value List<Length> heights source parameters.heights;
    value Angle angle source parameters.angle;
    value Length size source parameters.size;
    output Solid solid source steps.bar.solid;
    output Curve path source steps.line.curve;
  }
  parameters {
    parameter List<Length> positions default [0 m, 2.5 m, 8 m, 12 m];
    parameter List<Length> radii default [0.25 m, 1 m, 1 m, 0.2 m];
    parameter List<Length> heights default [0 m, 0 m, 0 m, 0.6 m];
    parameter Angle angle domain [0 deg, 360 deg] default 90 deg;
    parameter Length size domain [0.001 m, 0.2 m] default 0.02 m;
  }
  steps {
    // The bar's centre line lies a little more than its own radius inside
    // the skin, so the bar stays inside where the body tapers too.
    let Length inset = 1.2 * inputs.size;

    // One point per section, on a circle inset smaller than the skin.
    let List<Point> through = [];
    for each i in range(count(inputs.positions)) {
      check 2 * inset < inputs.radii[i];
      let Length reach = inputs.radii[i] - inset;
      module Geometry.Points.PointXYZ at;
      at.x = inputs.positions[i];
      at.y = reach * cos(inputs.angle);
      at.z = inputs.heights[i] + reach * sin(inputs.angle);
      append at.point to through;
    }

    module Geometry.Curves.Polyline line;
    line.points = through;
    module Geometry.Solids.PipeAlongCurve bar;
    bar.path = line.curve;
    bar.radius = inputs.size;
  }
}

MT Turned {
  // A turned section of the GasTurbine: an outline given as stations along the machine axis, revolved about it. The machine axis is X.
  descriptor { role Part; version "0.1"; usage Template; }

  about { summary "A body of revolution about the machine axis (X) from its half section: x gives the axial place and r the radius of each corner, in order round the outline. startAngle and sweep make a half or a sector (0 deg is +Y, 90 deg is up)."; useWhen "Use it for the discs, shafts, casings and rings of the GasTurbine, whose corners come from the gas path."; }

  outputs {
    output Solid solid source steps.body.solid;
  }

  parameters {
    parameter List<Length> x required;
    parameter List<Length> r required;
    parameter Angle startAngle domain [-360 deg,360 deg] default 0 deg;
    parameter Angle sweep domain [1 deg,360 deg] default 360 deg;
    parameter String material default "Steel";
    parameter String colour default "#8d949c";
  }

  steps {
    check count(inputs.x) == count(inputs.r);
    let List<Point> corners = [];
    let Real cy = cos(inputs.startAngle);
    let Real cz = sin(inputs.startAngle);
    for each k in range(count(inputs.x)) {
      let Length r = inputs.r[k];
      module Geometry.Points.PointXYZ corner(x: inputs.x[k], y: r * cy, z: r * cz);
      append corner.point to corners;
    }
    module Geometry.Profiles.ClosedPolygonProfile section;
    section.points = corners;
    module Geometry.Points.PointXYZ axisStart;
    axisStart.x = 0 m;
    module Geometry.Points.PointXYZ axisEnd;
    axisEnd.x = 1 m;
    module Geometry.Curves.TwoPointLine axis;
    axis.startPoint = axisStart.point; axis.endPoint = axisEnd.point;
    module Geometry.Solids.RevolveProfile turned;
    turned.profile = section.profile; turned.axis = axis.line; turned.angle = inputs.sweep;
    module Geometry.Operations.AssignMaterial body;
    body.solid = turned.solid; body.material = inputs.material; body.colour = inputs.colour;
  }
}

MT PlaceSolids {
  descriptor { version "0.1"; usage Template; }
  about { summary "Places every solid of a list with PlaceSolid: the same turn about the vertical axis through the origin and the same move for each. Use it to put an assembly's output lists (for example the parts of a bicycle) into a layout. axis, axisAt and axisSolid work as on PlaceSolid: the parts turn about a hinge line, or about a round face, hole rim or straight edge clicked on axisSolid, instead of the vertical axis through the origin. matrix (12 numbers: 3 rows of 4, the turn and then the shift in metres) gives the whole move straight, with any tilt, and replaces the turn and shift: the place an imported file gives a tilted sub-assembly."; useWhen "Use it to apply the same rotation and translation to a list of solids, for example to position multiple parts at once."; }
  outputs {
    value List<Solid> solids source parameters.solids;
    value Angle angle source parameters.angle;
    value Length dx source parameters.dx;
    value Length dy source parameters.dy;
    value Length dz source parameters.dz;
    value Line axis source parameters.axis optional;
    value Solid axisSolid source parameters.axisSolid optional;
    value List<Point> axisAt source parameters.axisAt;
    value List<Real> matrix source parameters.matrix;
    output List<Solid> placed source steps.placed;
  }
  parameters {
    parameter List<Solid> solids required;
    parameter Angle angle domain [-360 deg,360 deg] default 0 deg;
    parameter Length dx default 0 m; parameter Length dy default 0 m; parameter Length dz default 0 m;
    parameter Line axis optional;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
    parameter List<Real> matrix default [];
  }
  steps {
    let List<Solid> placed = [];
    for each item in inputs.solids {
      if count(inputs.matrix) > 0 {
        module Geometry.Operations.MoveCopy tilted;
        tilted.solid = item;
        tilted.matrix = inputs.matrix;
        append tilted.solid to placed;
      } else {
        module Geometry.Operations.PlaceSolid copy;
        copy.solid = item;
        copy.angle = inputs.angle;
        copy.dx = inputs.dx; copy.dy = inputs.dy; copy.dz = inputs.dz;
        // Tool guide TG-109 (2026-12-09): the hinge by a click, as on Place
        copy.axis = inputs.axis; copy.axisSolid = inputs.axisSolid; copy.axisAt = inputs.axisAt;
        append copy.solid to placed;
      }
    }
  }
}

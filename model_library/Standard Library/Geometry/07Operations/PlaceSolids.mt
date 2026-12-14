MT PlaceSolids {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "Places every solid of a list with PlaceSolid: the same turn about the vertical axis through the origin and the same move for each. Use it to put an assembly's output lists (for example the parts of a bicycle) into a layout. axis, axisAt and axisSolid work as on PlaceSolid: the parts turn about a hinge line, or about a round face, hole rim or straight edge clicked on axisSolid, instead of the vertical axis through the origin."; useWhen "Use it to apply the same rotation and translation to a list of solids, for example to position multiple parts at once."; }
  methodSignature {
    value List<Solid> solids source configuration.solids;
    value Angle angle source configuration.angle;
    value Length dx source configuration.dx;
    value Length dy source configuration.dy;
    value Length dz source configuration.dz;
    value Line axis source configuration.axis optional;
    value Solid axisSolid source configuration.axisSolid optional;
    value List<Point> axisAt source configuration.axisAt;
    output List<Solid> placed source algorithm.placed;
  }
  configuration {
    parameter List<Solid> solids required;
    parameter Angle angle domain [-360 deg,360 deg] default 0 deg;
    parameter Length dx default 0 m; parameter Length dy default 0 m; parameter Length dz default 0 m;
    parameter Line axis optional;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
  }
  algorithm {
    let List<Solid> placed = [];
    for each item in inputs.solids {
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

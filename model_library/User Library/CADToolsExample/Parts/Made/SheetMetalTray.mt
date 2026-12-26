MT SheetMetalTray {
  // SHEET METAL. A part of the controller stand: the front left corner of the tray's outside is on the origin, its underside on z = 0.
  descriptor { role Part; version "0.1"; usage Template; }

  about { summary "A folded sheet-metal tray: a base flange that carries the sheet rules (thickness, bend radius, K-factor), an upright edge flange on each of its four edges, four holes for the machined plate's screws and a cable hole at the back. blank is its flat pattern, laid beside it for the laser cutter; the stand uses only tray. Each flange edge is named by a point that follows the sizes, so the tray resizes without redrawing."; }

  outputs {
    output Solid tray source steps.tray.solid;
    output Solid blank source steps.blank.solid;
    output Point plateSeat source steps.plateSeatAt.point;
    output Point runner source steps.runnerAt.point;
  }

  parameters {
    parameter Length length domain [0.2 m,0.3 m] default 0.24 m;
    parameter Length depth domain [0.2 m,0.5 m] default 0.28 m;
    parameter Length height domain [0.01 m,0.1 m] default 0.03 m;
    parameter Length thickness domain [0.0008 m,0.003 m] default 0.0015 m;
    parameter Length bendRadius domain [0.0008 m,0.006 m] default 0.002 m;
    parameter Length holesX domain [0.05 m,0.25 m] default 0.18 m;
    parameter Length holesY domain [0.05 m,0.25 m] default 0.14 m;
  }

  steps {
    module Geometry.Planes.StandardPlane ground;
    ground.orientation = "XY";
    module Geometry.Points.PointXYZ a;
    a.x = 0 m; a.y = 0 m; a.z = 0 m;
    module Geometry.Points.PointXYZ b;
    b.x = inputs.length; b.y = 0 m; b.z = 0 m;
    module Geometry.Points.PointXYZ c;
    c.x = inputs.length; c.y = inputs.depth; c.z = 0 m;
    module Geometry.Points.PointXYZ d;
    d.x = 0 m; d.y = inputs.depth; d.z = 0 m;
    module Geometry.Profiles.ClosedPolygonProfile outline;
    outline.points = [a.point, b.point, c.point, d.point];
    module Geometry.SheetMetal.BaseFlange base;
    base.profile = outline.profile; base.plane = ground.plane; base.thickness = inputs.thickness; base.bendRadius = inputs.bendRadius; base.kFactor = 0.44;

    // ---- the four walls: "material inside" keeps the outside of the tray at length x depth
    module Geometry.Points.PointXYZ leftEdge;
    leftEdge.x = 0 m; leftEdge.y = inputs.depth / 2; leftEdge.z = inputs.thickness;
    module Geometry.Points.PointXYZ rightEdge;
    rightEdge.x = inputs.length; rightEdge.y = inputs.depth / 2; rightEdge.z = inputs.thickness;
    module Geometry.Points.PointXYZ frontEdge;
    frontEdge.x = inputs.length / 2; frontEdge.y = 0 m; frontEdge.z = inputs.thickness;
    module Geometry.Points.PointXYZ backEdge;
    backEdge.x = inputs.length / 2; backEdge.y = inputs.depth; backEdge.z = inputs.thickness;
    module Geometry.SheetMetal.EdgeFlange walls;
    walls.sheet = base.solid; walls.at = [rightEdge.point, leftEdge.point, frontEdge.point, backEdge.point];
    walls.length = inputs.height; walls.lengthFrom = "outer"; walls.position = "material inside";

    // ---- holes: the plate's four M5 clearance holes and a 16 mm cable hole behind the plate
    let List<Point> plateHoles = [];
    for each sx in [-1, 1] {
      for each sy in [-1, 1] {
        module Geometry.Points.PointXYZ plateHole;
        plateHole.x = inputs.length / 2 + sx * inputs.holesX / 2; plateHole.y = inputs.depth / 2 + sy * inputs.holesY / 2; plateHole.z = inputs.thickness;
        append plateHole.point to plateHoles;
      }
    }
    module Geometry.Hardware.IsoHoleSeries drilled;
    drilled.solid = walls.solid; drilled.at = plateHoles; drilled.size = "M5";
    module Geometry.Operations.HoleSolid cableHole;
    cableHole.solid = drilled.solid; cableHole.x = inputs.length / 2; cableHole.y = inputs.depth - 0.025 m; cableHole.z = inputs.thickness;
    cableHole.diameter = 16 mm; cableHole.depth = inputs.thickness * 3;
    module Geometry.Operations.AssignMaterial tray;
    tray.solid = cableHole.solid; tray.material = "Steel"; tray.colour = "#8d99a6";

    // ---- where it is joined: the plate's seat in the middle of the floor, and the left edge that runs along the rail
    module Geometry.Points.PointXYZ plateSeatAt;
    plateSeatAt.x = inputs.length / 2; plateSeatAt.y = inputs.depth / 2; plateSeatAt.z = inputs.thickness;
    module Geometry.Points.PointXYZ runnerAt;
    runnerAt.x = 0 m; runnerAt.y = inputs.depth / 2; runnerAt.z = 0 m;

    // ---- the flat pattern
    module Geometry.SheetMetal.FlatPattern flat;
    flat.sheet = tray.solid;
    module Geometry.Operations.TranslateSolid blank;
    blank.solid = flat.solid; blank.dx = inputs.length + inputs.height * 2 + 0.05 m; blank.dy = 0 m; blank.dz = 0 m;
  }
}

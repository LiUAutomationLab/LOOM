MT HoleSolid {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "Drills a round hole straight down (-Z) into a solid: the hole starts at the point x, y, z on the top face and goes depth deep. Use a depth larger than the part for a through hole. The tool overshoots the start by 1% of the depth so no coplanar faces remain. Material is kept. at (a click on any face of the solid) drills the hole there instead, square into that face (along the inward normal), so it is not only straight down; x, y, z are then not used."; useWhen "Use it to drill a plain round hole where you click on a face, or at typed x, y, z coordinates straight down."; }
  methodSignature {
    value Solid solid source configuration.solid;
    value Length x source configuration.x;
    value Length y source configuration.y;
    value Length z source configuration.z;
    values configuration;
    output Solid solid source algorithm.cut.solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Length x default 0 m; parameter Length y default 0 m; parameter Length z default 0 m;
    parameter Length diameter domain [0.0001 m,100 m] default 0.006 m;
    parameter Length depth domain [0.0001 m,1000 m] default 0.01 m;
    parameter List<Point> at default [];
  }
  algorithm {
    module Geometry.Points.PointXYZ top; module Geometry.Points.PointXYZ bottom;
    module Geometry.Curves.TwoPointLine axis;
    module Geometry.Solids.Cylinder drill;
    module Geometry.Boolean.BooleanDifference cut;
    top.x = inputs.x; top.y = inputs.y; top.z = inputs.z + inputs.depth * 0.01;
    bottom.x = inputs.x; bottom.y = inputs.y; bottom.z = inputs.z - inputs.depth;
    axis.startPoint = top.point; axis.endPoint = bottom.point;
    drill.axis = axis.line; drill.radius = inputs.diameter / 2;
    // Tool guide TG-117/216 (2026-12-09): a click on a face carries the drill (made at x, y, z going -Z) onto the face at the click, going
    // into it along the face normal (FaceFrame, as Boss uses); with no click it stays where it was typed
    module Geometry.Operations.FaceFrame placed;
    placed.solid = drill.solid; placed.part = inputs.solid; placed.at = inputs.at;
    placed.x = inputs.x; placed.y = inputs.y; placed.z = inputs.z;
    cut.target = inputs.solid; cut.tool = placed.solid;
  }
}

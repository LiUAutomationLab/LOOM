MT MachinedPlate {
  // MACHINING AND HOLES. A part of the controller stand: the centre of the plate's underside is on the origin; x along the length, z up.
  descriptor { role Part; version "0.1"; usage Template; }

  about { summary "A machined aluminium mounting plate: a block with rounded corners and a chamfered top edge, a milled pocket to save weight, four counterbored M5 holes for the screws that hold it in the tray (one Hole series, however many holes) and four tapped M4 holes for the housing. Its detail drawing is Documents/Drawings/MachinedPlateDrawing.mt."; }

  outputs {
    output Solid solid source steps.plate.solid;
    output Point foot source steps.footAt.point;
    output Point housingSeat source steps.housingSeatAt.point;
  }

  parameters {
    parameter Length length domain [0.12 m,0.4 m] default 0.2 m;
    parameter Length depth domain [0.1 m,0.4 m] default 0.16 m;
    parameter Length thickness domain [0.007 m,0.02 m] default 0.008 m;
    parameter Length holesX domain [0.05 m,0.35 m] default 0.18 m;
    parameter Length holesY domain [0.05 m,0.35 m] default 0.14 m;
    parameter Length housingX domain [0.03 m,0.3 m] default 0.12 m;
    parameter Length housingY domain [0.03 m,0.3 m] default 0.07 m;
    parameter Length pocketDepth domain [0.001 m,0.015 m] default 0.004 m;
  }

  steps {
    check inputs.pocketDepth < inputs.thickness;
    module Geometry.Points.PointXYZ blankCorner;
    blankCorner.x = 0 m - inputs.length / 2; blankCorner.y = 0 m - inputs.depth / 2; blankCorner.z = 0 m;
    module Geometry.Solids.Box blank;
    blank.corner = blankCorner.point; blank.sizeX = inputs.length; blank.sizeY = inputs.depth; blank.sizeZ = inputs.thickness;
    module Geometry.Operations.FilletEdges rounded;
    rounded.solid = blank.solid; rounded.radius = 8 mm; rounded.selector = "parallel-z";
    module Geometry.Operations.ChamferEdges chamfered;
    chamfered.solid = rounded.solid; chamfered.distance = 1 mm; chamfered.selector = "top";

    // ---- the pocket: inside the housing's four holes, its corners the radius of a 10 mm end mill
    module Geometry.Points.PointXYZ pocketCorner;
    pocketCorner.x = 0.012 m - inputs.housingX / 2; pocketCorner.y = 0.012 m - inputs.housingY / 2; pocketCorner.z = inputs.thickness - inputs.pocketDepth;
    module Geometry.Solids.Box pocketBlock;
    pocketBlock.corner = pocketCorner.point; pocketBlock.sizeX = inputs.housingX - 0.024 m; pocketBlock.sizeY = inputs.housingY - 0.024 m;
    pocketBlock.sizeZ = inputs.pocketDepth + 0.001 m;
    module Geometry.Operations.FilletEdges pocketTool;
    pocketTool.solid = pocketBlock.solid; pocketTool.radius = 5 mm; pocketTool.selector = "parallel-z";
    module Geometry.Boolean.BooleanDifference pocketed;
    pocketed.target = chamfered.solid; pocketed.tool = pocketTool.solid;

    // ---- the two hole series
    let List<Point> trayHoles = [];
    let List<Point> housingHoles = [];
    for each sx in [-1, 1] {
      for each sy in [-1, 1] {
        module Geometry.Points.PointXYZ trayHole;
        trayHole.x = sx * inputs.holesX / 2; trayHole.y = sy * inputs.holesY / 2; trayHole.z = inputs.thickness;
        append trayHole.point to trayHoles;
        module Geometry.Points.PointXYZ housingHole;
        housingHole.x = sx * inputs.housingX / 2; housingHole.y = sy * inputs.housingY / 2; housingHole.z = inputs.thickness;
        append housingHole.point to housingHoles;
      }
    }
    module Geometry.Hardware.IsoHoleSeries counterbored;
    counterbored.solid = pocketed.solid; counterbored.at = trayHoles; counterbored.size = "M5"; counterbored.kind = "counterbore";
    module Geometry.Hardware.IsoHoleSeries tapped;
    tapped.solid = counterbored.solid; tapped.at = housingHoles; tapped.size = "M4"; tapped.kind = "tapped";
    module Geometry.Operations.AssignMaterial plate;
    plate.solid = tapped.solid; plate.material = "Aluminium 6061"; plate.finish = "anodised";

    // ---- where it is joined: its foot in the tray, and the seat the housing stands on
    module Geometry.Points.PointXYZ footAt;
    footAt.x = 0 m; footAt.y = 0 m; footAt.z = 0 m;
    module Geometry.Points.PointXYZ housingSeatAt;
    housingSeatAt.x = 0 m; housingSeatAt.y = 0 m; housingSeatAt.z = inputs.thickness;
  }
}

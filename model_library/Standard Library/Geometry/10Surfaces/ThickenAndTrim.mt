MT ThickenAndTrim {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "A plate from a skin in one step: the surface is thickened along a direction (dx, dy, dz), then cut to an outline and its openings, each drawn on a plane square to that direction and carried straight through the plate along it (as a panel is cut from a curved skin by a vertical cut). outline is the closed profile the plate keeps what is inside; openings are further closed profiles taken out of it. thickness is measured along the direction, so a plate thickened straight down is that thick straight down, whatever the slope of the skin."; useWhen "Use it to make a hatch, cover or fairing panel from a curved surface and its outline, instead of a Thicken surface, a Cut to outline and a cut for each opening."; }
  methodSignature {
    values configuration;
    output Solid solid source algorithm.body.solid;
  }
  configuration {
    parameter Surface surface required;
    parameter Length thickness domain [0.00001 m,10 m] default 1 mm;
    parameter Real dx domain [-1000,1000] default 0;
    parameter Real dy domain [-1000,1000] default 0;
    parameter Real dz domain [-1000,1000] default -1;
    parameter ClosedProfile outline required;
    parameter Plane plane required;
    parameter List<ClosedProfile> openings default [];
    parameter Length reach domain [0.001 m,100 m] default 1 m;
  }
  algorithm {
    module Geometry.Surfaces.ThickenSurface plate;
    plate.surface = inputs.surface; plate.thickness = inputs.thickness; plate.side = "normal";
    plate.dx = inputs.dx; plate.dy = inputs.dy; plate.dz = inputs.dz;
    module Geometry.Solids.ExtrudeTwoSides trimmed;
    trimmed.profile = inputs.outline; trimmed.plane = inputs.plane; trimmed.distance = inputs.reach; trimmed.distance2 = inputs.reach;
    trimmed.operation = "intersect"; trimmed.targets = [plate.solid];
    let List<Solid> cutters = [];
    for each opening in inputs.openings {
      module Geometry.Solids.ExtrudeTwoSides hole;
      hole.profile = opening; hole.plane = inputs.plane; hole.distance = inputs.reach; hole.distance2 = inputs.reach;
      append hole.solid to cutters;
    }
    let List<Solid> result = [];
    if count(inputs.openings) > 0 {
      module Geometry.Boolean.BooleanDifference opened;
      opened.target = trimmed.solid; opened.tool = cutters[0]; opened.tools = cutters;
      append opened.solid to result;
    } else {
      append trimmed.solid to result;
    }
    module Geometry.Operations.TranslateSolid body;
    body.solid = result[0]; body.dx = 0 mm; body.dy = 0 mm; body.dz = 0 mm;
  }
}

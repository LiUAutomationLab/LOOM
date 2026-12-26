MT HousingMould {
  // MOULDS. The tool that makes MouldedHousing: not in the stand, but made from the same part, so it follows when the housing changes.
  descriptor { role Part; version "0.1"; usage Template; }

  about { summary "The injection mould for MouldedHousing: a steel block round the part, split at the part's rim into a cavity (the outside of the housing) and a core (the inside). Shut-off mould closes the four floor holes and gives the steel inside the open box to the core, and the pins that leave the screw holes to the core too. open lifts the core off along the pull direction to show both halves. The hinge hole is not in the tool: it is drilled afterwards."; }

  outputs {
    output Solid cavity source steps.cavityNamed.solid;
    output Solid core source steps.coreNamed.solid;
  }

  parameters {
    parameter Length margin domain [0.015 m,0.08 m] default 0.025 m;
    parameter Length height domain [0.03 m,0.12 m] default 0.05 m;
    parameter Angle draft domain [0.5 deg,5 deg] default 1.5 deg;
    parameter Length open domain [0 m,0.4 m] default 0.12 m;
  }

  steps {
    module CADToolsExample.Parts.Made.MouldedHousing part;
    part.height = inputs.height; part.draft = inputs.draft; part.drilled = false;
    module Geometry.Points.PointXYZ rim;
    rim.x = 0 m; rim.y = 0 m; rim.z = inputs.height;
    module Geometry.Planes.PlaneThroughPointNormal parting;
    parting.point = rim.point; parting.nx = 0; parting.ny = 0; parting.nz = -1;   // toward the cavity, which is under the rim
    module Geometry.Operations.ShutOffMould mould;
    mould.solid = part.solid; mould.plane = parting.plane; mould.margin = inputs.margin;
    module Geometry.Operations.TranslateSolid lifted;
    lifted.solid = mould.core; lifted.dx = 0 m; lifted.dy = 0 m; lifted.dz = inputs.open;
    module Geometry.Operations.AssignMaterial cavityMade;
    cavityMade.solid = mould.cavity; cavityMade.material = "Steel"; cavityMade.colour = "#7c8894";
    module Geometry.Operations.SetProperty cavityNamed;
    cavityNamed.solid = cavityMade.solid; cavityNamed.name = "Name"; cavityNamed.value = "Mould cavity";
    module Geometry.Operations.AssignMaterial coreMade;
    coreMade.solid = lifted.solid; coreMade.material = "Steel"; coreMade.colour = "#a9b3bd";
    module Geometry.Operations.SetProperty coreNamed;
    coreNamed.solid = coreMade.solid; coreNamed.name = "Name"; coreNamed.value = "Mould core";
  }
}

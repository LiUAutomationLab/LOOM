MT Pedal {
  // drawn with the spindle on the origin along +Y (hand right) or -Y (hand left), outward from the crank face at y = 0
  descriptor { generatedBy "tools/models/gen_bicycle.py"; role Part; version "0.1"; usage Template; }
  about { summary "Platform pedal: a 100 x 48 x 20 mm box, rounded 5 mm and shelled to a 2.5 mm wall open underneath, 10 mm out from the crank face. hand left makes the left pedal, the same shape on the other side."; }
  outputs {
    output Solid solid source steps.pedal.solid;
  }
  parameters {
    parameter String hand domain ["right", "left"] default "right";
  }
  steps {
    let Length inner = if inputs.hand == "left" then -0.058 m else 0.01 m;
    let Length middle = if inputs.hand == "left" then -0.034 m else 0.034 m;
    module Geometry.Points.PointXYZ boxCorner;
    boxCorner.x = -0.05 m;
    boxCorner.y = inner;
    boxCorner.z = -0.01 m;
    module Geometry.Solids.Box block;
    block.corner = boxCorner.point;
    block.sizeX = 0.1 m;
    block.sizeY = 0.048 m;
    block.sizeZ = 0.02 m;
    module Geometry.Operations.AssignMaterial alloy;
    alloy.solid = block.solid; alloy.material = "Aluminium 6061";
    module Geometry.Operations.FilletEdges rounded;
    rounded.solid = alloy.solid;
    rounded.radius = 0.005 m;
    rounded.selector = "all";
    // shelled from the underside
    module Geometry.Points.PointXYZ underside;
    underside.x = 0 m;
    underside.y = middle;
    underside.z = -0.01 m;
    module Geometry.Operations.ShellSolid shell;
    shell.solid = rounded.solid;
    shell.thickness = 0.0025 m;
    shell.at = [underside.point];
    module Geometry.Operations.BodyAppearance pedal;
    pedal.solid = shell.solid; pedal.colour = "#1b1c1e";
  }
}

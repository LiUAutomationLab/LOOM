MT HingedLid {
  // A part of the controller stand: the hinge axis is on x through the origin, the closed lid in front of it (-y), z up.
  descriptor { role Part; version "0.1"; usage Template; }

  about { summary "The housing's lid with its hinge pin: a flat cover with rounded corners, two ears at the back that take the 4 mm steel pin either side of the housing's lug, and a finger lip at the front. Drawn on its hinge axis, so the assembly's revolute joint turns it about the origin. Bodies, in order: lid, pin."; }

  outputs {
    output Solid lid source steps.lid.solid;
    output Solid pin source steps.pin.solid;
    output Point hinge source steps.hinge.point;
  }

  parameters {
    parameter Length length domain [0.08 m,0.31 m] default 0.1526 m;
    parameter Length depth domain [0.06 m,0.26 m] default 0.1026 m;
    parameter Length thickness domain [0.002 m,0.006 m] default 0.003 m;
  }

  steps {
    // the cover lies 5.5 mm above the axis (on the housing's rim) and ends 6 mm in front of it (at the rim's back)
    let Length under = 0.0055 m;
    module Geometry.Points.PointXYZ coverCorner;
    coverCorner.x = 0 m - inputs.length / 2; coverCorner.y = -0.006 m - inputs.depth; coverCorner.z = under;
    module Geometry.Solids.Box coverBlock;
    coverBlock.corner = coverCorner.point; coverBlock.sizeX = inputs.length; coverBlock.sizeY = inputs.depth; coverBlock.sizeZ = inputs.thickness;
    module Geometry.Operations.FilletEdges cover;
    cover.solid = coverBlock.solid; cover.radius = 10 mm; cover.selector = "parallel-z";
    module Geometry.Points.PointXYZ lipCorner;
    lipCorner.x = -0.02 m; lipCorner.y = -0.013 m - inputs.depth; lipCorner.z = under;
    module Geometry.Solids.Box lip;
    lip.corner = lipCorner.point; lip.sizeX = 0.04 m; lip.sizeY = 0.008 m; lip.sizeZ = inputs.thickness;

    // ---- ears: a round eye on the axis and an arm back up to the cover, clear of the housing when the lid turns
    let List<Length> earStarts = [-0.0265 m, 0.0155 m];
    let List<Solid> earPieces = [lip.solid];
    for each start in earStarts {
      module Geometry.Points.PointXYZ eyeStart;
      eyeStart.x = start; eyeStart.y = 0 m; eyeStart.z = 0 m;
      module Geometry.Solids.CylinderAt eye;
      eye.base = eyeStart.point; eye.direction = "X"; eye.height = 0.011 m; eye.radius = 0.0055 m;
      append eye.solid to earPieces;
      module Geometry.Points.PointXYZ postCorner;
      postCorner.x = start; postCorner.y = -0.0055 m; postCorner.z = 0 m;
      module Geometry.Solids.Box post;
      post.corner = postCorner.point; post.sizeX = 0.011 m; post.sizeY = 0.011 m; post.sizeZ = under + inputs.thickness;
      append post.solid to earPieces;
      module Geometry.Points.PointXYZ armCorner;
      armCorner.x = start; armCorner.y = -0.008 m; armCorner.z = under;
      module Geometry.Solids.Box arm;
      arm.corner = armCorner.point; arm.sizeX = 0.011 m; arm.sizeY = 0.008 m; arm.sizeZ = inputs.thickness;
      append arm.solid to earPieces;
    }
    module Geometry.Boolean.BooleanUnion joined;
    joined.target = cover.solid; joined.tool = earPieces[0]; joined.tools = earPieces;

    module Geometry.Points.PointXYZ pinStart;
    pinStart.x = -0.0265 m; pinStart.y = 0 m; pinStart.z = 0 m;
    module Geometry.Solids.CylinderAt pinRod;
    pinRod.base = pinStart.point; pinRod.direction = "X"; pinRod.height = 0.053 m; pinRod.radius = 0.002 m;
    module Geometry.Boolean.BooleanDifference bored;
    bored.target = joined.solid; bored.tool = pinRod.solid;
    module Geometry.Operations.AssignMaterial lid;
    lid.solid = bored.solid; lid.material = "ABS Plastic"; lid.colour = "#23486b";
    module Geometry.Operations.AssignMaterial pinMade;
    pinMade.solid = pinRod.solid; pinMade.material = "Stainless Steel 304";
    module Geometry.Operations.SetProperty pin;
    pin.solid = pinMade.solid; pin.name = "Name"; pin.value = "Hinge pin 4 x 53";

    // ---- both are joined to the housing on the hinge axis
    module Geometry.Points.PointXYZ hinge;
    hinge.x = 0 m; hinge.y = 0 m; hinge.z = 0 m;
  }
}

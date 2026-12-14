MT ScNeck {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "The front neck as a weldment, in world coordinates: a round tube (a Frame member) from the deck up to the base of the fold hinge, trimmed flat to a plane just above the deck, with a base plate (four bolt holes) standing on the deck, an end cap inside its top and a gusset behind the tube. The plate and the gusset are separate parts: WeldAtContact finds where each touches and welds a fillet right round the tube on the plate and along the gusset's foot, following the ellipse an inclined tube leaves."; }
  methodSignature {
    values configuration;
    output List<Solid> parts source algorithm.parts;
  }
  configuration {
    parameter Length footX domain [0.05 m,1.5 m] default 0.64 m;
    parameter Length footZ domain [0.01 m,0.5 m] default 0.097 m;
    parameter Length headX domain [0.05 m,1.5 m] default 0.8 m;
    parameter Length headZ domain [0.05 m,0.8 m] default 0.266 m;
  }
  algorithm {
    let List<Solid> parts = [];
    let Length plateT = 0.004 m;
    let Length topZ = inputs.footZ + plateT;
    // ---- the tube, drawn from below the deck so the trim has something to cut
    module Geometry.Points.PointXYZ pathA;
    pathA.x = inputs.footX - 0.01 m;
    pathA.y = 0 m;
    pathA.z = inputs.footZ - 0.02 m;
    module Geometry.Points.PointXYZ pathB;
    pathB.x = inputs.headX;
    pathB.y = 0 m;
    pathB.z = inputs.headZ;
    module Geometry.Curves.TwoPointLine neckPath; neckPath.startPoint = pathA.point; neckPath.endPoint = pathB.point;
    module Geometry.Weldments.FrameMember tube;
    tube.paths = [neckPath.line];
    tube.index = 0;
    tube.profile = "CHS";
    tube.width = 0.028 m;
    tube.wall = 0.002 m;
    tube.corner = "none";
    tube.material = "Aluminium 6061";
    let Length faceX = (inputs.footX - 0.01 m) + (topZ - (inputs.footZ - 0.02 m)) / (inputs.headZ - (inputs.footZ - 0.02 m)) * (inputs.headX - inputs.footX + 0.01 m);
    module Geometry.Points.PointXYZ planePoint;
    planePoint.x = faceX;
    planePoint.y = 0 m;
    planePoint.z = topZ;
    module Geometry.Planes.PlaneThroughPointNormal footPlane;
    footPlane.point = planePoint.point;
    footPlane.nx = 0;
    footPlane.ny = 0;
    footPlane.nz = 1;
    module Geometry.Weldments.TrimExtendMember trimmed;
    trimmed.member = tube.solid;
    trimmed.plane = footPlane.plane;
    trimmed.end = "start";
    module Geometry.Points.PointXYZ capPoint;
    capPoint.x = inputs.headX;
    capPoint.y = 0.013 m;
    capPoint.z = inputs.headZ;
    module Geometry.Weldments.EndCap capped;
    capped.solid = trimmed.solid;
    capped.at = capPoint.point;
    capped.thickness = 0.003 m;
    capped.direction = "internal";
    capped.inset = 0.004 m;
    append capped.solid to parts;
    // ---- the base plate: a separate part standing on the deck with a bolt hole at each corner
    module FoldingScooter.library.ScRoundBlock plateBlank;
    plateBlank.x1 = faceX - 0.0475 m;
    plateBlank.y1 = 0 m - 0.044 m;
    plateBlank.z1 = inputs.footZ;
    plateBlank.x2 = faceX + 0.0475 m;
    plateBlank.y2 = 0.044 m;
    plateBlank.z2 = topZ;
    plateBlank.radius = 0.0015 m;
    plateBlank.material = "Aluminium 6061";
    module Geometry.Operations.HoleSolid plateHole_0;
    plateHole_0.solid = plateBlank.solid;
    plateHole_0.x = faceX - 0.03925 m;
    plateHole_0.y = 0 m - 0.03 m;
    plateHole_0.z = topZ;
    plateHole_0.diameter = 0.0055 m;
    plateHole_0.depth = 0.01 m;
    module Geometry.Operations.HoleSolid plateHole_1;
    plateHole_1.solid = plateHole_0.solid;
    plateHole_1.x = faceX + 0.03925 m;
    plateHole_1.y = 0 m - 0.03 m;
    plateHole_1.z = topZ;
    plateHole_1.diameter = 0.0055 m;
    plateHole_1.depth = 0.01 m;
    module Geometry.Operations.HoleSolid plateHole_2;
    plateHole_2.solid = plateHole_1.solid;
    plateHole_2.x = faceX - 0.03925 m;
    plateHole_2.y = 0.03 m;
    plateHole_2.z = topZ;
    plateHole_2.diameter = 0.0055 m;
    plateHole_2.depth = 0.01 m;
    module Geometry.Operations.HoleSolid plateHole_3;
    plateHole_3.solid = plateHole_2.solid;
    plateHole_3.x = faceX + 0.03925 m;
    plateHole_3.y = 0.03 m;
    plateHole_3.z = topZ;
    plateHole_3.diameter = 0.0055 m;
    plateHole_3.depth = 0.01 m;
    module Geometry.Operations.AssignMaterial plate; plate.solid = plateHole_3.solid; plate.material = "Aluminium 6061";
    append plate.solid to parts;
    // ---- four M5 bolts through the plate's holes and the deck, each with a nut under the deck
    module FoldingScooter.library.ScrewAt boltsL;
    boltsL.x = faceX - 0.03925 m;
    boltsL.y = 0 m - 0.03 m;
    boltsL.z = topZ;
    boltsL.nx = 0;
    boltsL.ny = 0;
    boltsL.nz = 1;
    boltsL.diameter = 0.005 m;
    boltsL.length = 0.0105 m;
    boltsL.count = 2;
    boltsL.dx = 0.0785 m;
    module FoldingScooter.library.ScrewAt boltsR;
    boltsR.x = faceX - 0.03925 m;
    boltsR.y = 0.03 m;
    boltsR.z = topZ;
    boltsR.nx = 0;
    boltsR.ny = 0;
    boltsR.nz = 1;
    boltsR.diameter = 0.005 m;
    boltsR.length = 0.0105 m;
    boltsR.count = 2;
    boltsR.dx = 0.0785 m;
    for each piece in boltsL.parts { append piece to parts; }
    for each piece in boltsR.parts { append piece to parts; }
    module FoldingScooter.library.ScNut boltNut; boltNut.diameter = 0.005 m;
    module Geometry.Points.PointXYZ zeroPoint;
    zeroPoint.x = 0 m;
    zeroPoint.y = 0 m;
    zeroPoint.z = 0 m;
    module Geometry.Points.PointXYZ nutSpotL;
    nutSpotL.x = faceX - 0.03925 m;
    nutSpotL.y = 0 m - 0.03 m;
    nutSpotL.z = inputs.footZ - 0.002 m;
    module Geometry.Points.PointXYZ nutSpotR;
    nutSpotR.x = faceX - 0.03925 m;
    nutSpotR.y = 0.03 m;
    nutSpotR.z = inputs.footZ - 0.002 m;
    module Geometry.Assembly.MateSolid nutPlacedL;
    nutPlacedL.solid = boltNut.solid;
    nutPlacedL.fromPoint = zeroPoint.point;
    nutPlacedL.fromNx = 0;
    nutPlacedL.fromNy = 0;
    nutPlacedL.fromNz = 1;
    nutPlacedL.toPoint = nutSpotL.point;
    nutPlacedL.toNx = 0;
    nutPlacedL.toNy = 0;
    nutPlacedL.toNz = 0 - 1;
    module Geometry.Assembly.MateSolid nutPlacedR;
    nutPlacedR.solid = boltNut.solid;
    nutPlacedR.fromPoint = zeroPoint.point;
    nutPlacedR.fromNx = 0;
    nutPlacedR.fromNy = 0;
    nutPlacedR.fromNz = 1;
    nutPlacedR.toPoint = nutSpotR.point;
    nutPlacedR.toNx = 0;
    nutPlacedR.toNy = 0;
    nutPlacedR.toNz = 0 - 1;
    module Geometry.Operations.LinearPattern nutsL;
    nutsL.solid = nutPlacedL.solid;
    nutsL.dx = 0.0785 m;
    nutsL.dy = 0 m;
    nutsL.dz = 0 m;
    nutsL.count = 2;
    module Geometry.Operations.LinearPattern nutsR;
    nutsR.solid = nutPlacedR.solid;
    nutsR.dx = 0.0785 m;
    nutsR.dy = 0 m;
    nutsR.dz = 0 m;
    nutsR.count = 2;
    for each piece in nutsL.solids { append piece to parts; }
    for each piece in nutsR.solids { append piece to parts; }
    // ---- a gusset behind the tube, standing on the plate
    let Length rearX = faceX - 0.0175 m;
    let Real lean = (inputs.headX - inputs.footX + 0.01 m) / (inputs.headZ - (inputs.footZ - 0.02 m));
    module Geometry.Points.PointXYZ gC;
    gC.x = rearX;
    gC.y = 0 m;
    gC.z = topZ;
    module Geometry.Points.PointXYZ gA;
    gA.x = rearX - 0.025 m;
    gA.y = 0 m;
    gA.z = topZ;
    module Geometry.Points.PointXYZ gB;
    gB.x = rearX + 0.045 m * lean;
    gB.y = 0 m;
    gB.z = topZ + 0.045 m;
    module Geometry.Weldments.Gusset brace;
    brace.corner = gC.point;
    brace.alongA = gA.point;
    brace.alongB = gB.point;
    brace.thickness = 0.004 m;
    brace.clip = 0.003 m;
    brace.material = "Aluminium 6061";
    append brace.solid to parts;
    // ---- welds, found where the parts touch: right round the tube on the plate, and along the gusset's foot
    module Geometry.Weldments.WeldAtContact ringWeld;
    ringWeld.solidA = plate.solid;
    ringWeld.solidB = capped.solid;
    ringWeld.size = 0.003 m;
    ringWeld.process = "MIG";
    ringWeld.material = "Aluminium 6061";
    for each bead in ringWeld.beads { append bead to parts; }
    // the gusset is welded to the plate and tube taken as one piece, so a bead is never laid where the tube already fills the corner
    module Geometry.Boolean.BooleanUnion plateAndTube;
    plateAndTube.target = plate.solid;
    plateAndTube.tool = capped.solid;
    module Geometry.Weldments.WeldAtContact footWeld;
    footWeld.solidA = plateAndTube.solid;
    footWeld.solidB = brace.solid;
    footWeld.size = 0.003 m;
    footWeld.process = "MIG";
    footWeld.material = "Aluminium 6061";
    for each bead in footWeld.beads { append bead to parts; }
  }
}

MT GamingChair {
  descriptor { version "0.1"; usage Instance; }
  about { summary "IKEA STYRSPEL gaming chair, dark grey/grey, article 805.220.34: 71 x 69 cm, height 119-142 cm, seat 50 x 47 cm at 48-59 cm, armrests 65-81 cm, tested for 110 kg. Overall sizes and adjustment ranges are from IKEA; the shapes (five-star base, mesh back, headrest, 4D armrests) are estimated from the product photo. The chair faces +X, standing on the floor with its base centred on the origin. Colours are material names that can be changed."; }
  outputs {
    output Solid seat source steps.seat.solid;
    output Solid mechanism source steps.mechanism.solid;
    output Solid column source steps.column.solid;
    output Solid hub source steps.hub.solid;
    output List<Solid> baseArms source steps.baseArms;
    output List<Solid> castors source steps.castors;
    output Solid backMesh source steps.backMesh.solid;
    output List<Solid> backRails source steps.backRails;
    output Solid headPost source steps.headPost.solid;
    output Solid headPad source steps.headPad.solid;
    output List<Solid> armLinks source steps.armLinks;
    output List<Solid> armPosts source steps.armPosts;
    output List<Solid> armPads source steps.armPads;
  }
  parameters {
    parameter Length seatWidth domain [0.3 m,0.7 m] default 0.5 m;   // IKEA: 50 cm
    parameter Length seatDepth domain [0.3 m,0.7 m] default 0.47 m;   // IKEA: 47 cm
    parameter Length seatHeight domain [0.48 m,0.59 m] default 0.52 m;   // IKEA: adjustable 48-59 cm
    parameter Length armHeight domain [0.65 m,0.81 m] default 0.72 m;   // IKEA: adjustable 65-81 cm
    parameter Length headrestTop domain [1.18 m,1.42 m] default 1.24 m;   // IKEA: top of the headrest 118-142 cm
    parameter Length baseRadius domain [0.2 m,0.5 m] default 0.335 m;   // sets the base so the chair is about 69 cm deep (IKEA)
    parameter Length armY domain [0.2 m,0.5 m] default 0.32 m;   // IKEA overall width 71 cm
    parameter Length seatThickness domain [0.03 m,0.2 m] default 0.08 m;   // estimated
    parameter Length backHeight domain [0.2 m,0.9 m] default 0.46 m;   // estimated
    parameter Length backWidth domain [0.2 m,0.7 m] default 0.46 m;   // estimated
    parameter Length backThickness domain [0.01 m,0.1 m] default 0.03 m;   // estimated
    parameter Length headrestHeight domain [0.05 m,0.3 m] default 0.14 m;   // estimated
    parameter Length headrestWidth domain [0.1 m,0.5 m] default 0.28 m;   // estimated
    parameter Angle backTilt domain [0 deg,30 deg] default 10 deg;   // estimated
    parameter String meshColour default "Polypropylene #3d4044";   // backrest mesh
    parameter String frameColour default "Nylon 66 #6b6f74";   // base, column, back frame and armrest posts
    parameter String seatColour default "Foam #34363a";   // seat cushion
    parameter String accentColour default "ABS Plastic #c8102e";   // headrest and armrest pads: IKEA Accent Red, Blue, Purple, Green, Orange, Yellow or Light Grey
  }

  steps {
    // Levels: the underside of the seat and of the tilt mechanism below it.
    let Length seatUnderside = inputs.seatHeight - inputs.seatThickness;
    let Length mechanismUnderside = seatUnderside - 0.04 m;
    // The back leans back by backTilt from a line across the seat, 20 mm in from its rear edge, standing on the seat top.
    let Length backFootX = 0.03 m - inputs.seatDepth / 2 + 0.02 m;
    let Length backFootZ = inputs.seatHeight;
    let Length backTopX = backFootX - inputs.backHeight * sin(inputs.backTilt);
    let Length backTopZ = backFootZ + inputs.backHeight * cos(inputs.backTilt);

    // Seat and the tilt mechanism under it.
    module Geometry.Points.PointXYZ seatC;
    seatC.x = 0.03 m - inputs.seatDepth / 2; seatC.y = 0 m - inputs.seatWidth / 2; seatC.z = seatUnderside;
    module Geometry.Solids.Box seatRaw;
    seatRaw.corner = seatC.point;
    seatRaw.sizeX = inputs.seatDepth; seatRaw.sizeY = inputs.seatWidth; seatRaw.sizeZ = inputs.seatThickness;
    module Geometry.Operations.AssignMaterial seat;
    seat.solid = seatRaw.solid; seat.material = inputs.seatColour;
    module Geometry.Points.PointXYZ mechanismC;
    mechanismC.x = 0 m - 0.10 m; mechanismC.y = 0 m - 0.12 m; mechanismC.z = mechanismUnderside;
    module Geometry.Solids.Box mechanismRaw;
    mechanismRaw.corner = mechanismC.point;
    mechanismRaw.sizeX = 0.2 m; mechanismRaw.sizeY = 0.24 m; mechanismRaw.sizeZ = 0.04 m;
    module Geometry.Operations.AssignMaterial mechanism;
    mechanism.solid = mechanismRaw.solid; mechanism.material = inputs.frameColour;

    // Gas-lift column from the hub up to the mechanism, and the hub.
    module Geometry.Points.PointXYZ columnA;
    columnA.x = 0 m; columnA.y = 0 m; columnA.z = 0.09 m;
    module Geometry.Points.PointXYZ columnB;
    columnB.x = 0 m; columnB.y = 0 m; columnB.z = mechanismUnderside;
    module Geometry.Curves.TwoPointLine columnAx;
    columnAx.startPoint = columnA.point; columnAx.endPoint = columnB.point;
    module Geometry.Solids.Cylinder columnRaw;
    columnRaw.axis = columnAx.line; columnRaw.radius = 0.03 m;
    module Geometry.Operations.AssignMaterial column;
    column.solid = columnRaw.solid; column.material = inputs.frameColour;
    module Geometry.Points.PointXYZ hubA;
    hubA.x = 0 m; hubA.y = 0 m; hubA.z = 0.07 m;
    module Geometry.Points.PointXYZ hubB;
    hubB.x = 0 m; hubB.y = 0 m; hubB.z = 0.12 m;
    module Geometry.Curves.TwoPointLine hubAx;
    hubAx.startPoint = hubA.point; hubAx.endPoint = hubB.point;
    module Geometry.Solids.Cylinder hubRaw;
    hubRaw.axis = hubAx.line; hubRaw.radius = 0.06 m;
    module Geometry.Operations.AssignMaterial hub;
    hub.solid = hubRaw.solid; hub.material = inputs.frameColour;

    // Five-star base: an arm from the hub out to baseRadius every 72 deg, each with a castor under its tip.
    let List<Solid> baseArms = [];
    let List<Solid> castors = [];
    for each angle in [18 deg, 90 deg, 162 deg, 234 deg, 306 deg] {
      module Geometry.Points.PointXYZ armRoot;
      armRoot.x = 0 m; armRoot.y = 0 m; armRoot.z = 0.10 m;
      module Geometry.Points.PointXYZ armTip;
      armTip.x = inputs.baseRadius * cos(angle); armTip.y = inputs.baseRadius * sin(angle); armTip.z = 0.075 m;
      module Geometry.Curves.TwoPointLine baseArmAx;
      baseArmAx.startPoint = armRoot.point; baseArmAx.endPoint = armTip.point;
      module Geometry.Solids.RectBeam baseArmRaw;
      baseArmRaw.axis = baseArmAx.line;
      baseArmRaw.width = 0.06 m; baseArmRaw.height = 0.03 m; baseArmRaw.wall = 0 m;
      module Geometry.Operations.AssignMaterial baseArm;
      baseArm.solid = baseArmRaw.solid; baseArm.material = inputs.frameColour;
      append baseArm.solid to baseArms;
      module Geometry.Points.PointXYZ castorFoot;
      castorFoot.x = inputs.baseRadius * cos(angle); castorFoot.y = inputs.baseRadius * sin(angle); castorFoot.z = 0 m;
      module Geometry.Points.PointXYZ castorTop;
      castorTop.x = inputs.baseRadius * cos(angle); castorTop.y = inputs.baseRadius * sin(angle); castorTop.z = 0.07 m;
      module Geometry.Curves.TwoPointLine castorAx;
      castorAx.startPoint = castorFoot.point; castorAx.endPoint = castorTop.point;
      module Geometry.Solids.Cylinder castorRaw;
      castorRaw.axis = castorAx.line; castorRaw.radius = 0.025 m;
      module Geometry.Operations.AssignMaterial castor;
      castor.solid = castorRaw.solid; castor.material = "Rubber";
      append castor.solid to castors;
    }

    // Backrest: a mesh slab standing on the seat and leaning back, its width across the chair, with a frame rail on each side.
    module Geometry.Points.PointXYZ backBottom;
    backBottom.x = backFootX; backBottom.y = 0 m; backBottom.z = backFootZ;
    module Geometry.Points.PointXYZ backTop;
    backTop.x = backTopX; backTop.y = 0 m; backTop.z = backTopZ;
    module Geometry.Curves.TwoPointLine backMeshAx;
    backMeshAx.startPoint = backBottom.point; backMeshAx.endPoint = backTop.point;
    module Geometry.Solids.RectBeam backMeshRaw;
    backMeshRaw.axis = backMeshAx.line;
    backMeshRaw.width = inputs.backWidth; backMeshRaw.height = inputs.backThickness; backMeshRaw.wall = 0 m;
    module Geometry.Operations.AssignMaterial backMesh;
    backMesh.solid = backMeshRaw.solid; backMesh.material = inputs.meshColour;
    let List<Solid> backRails = [];
    for each side in [1, -1] {
      module Geometry.Points.PointXYZ backRailA;
      backRailA.x = backFootX; backRailA.y = side * inputs.backWidth / 2; backRailA.z = backFootZ;
      module Geometry.Points.PointXYZ backRailB;
      backRailB.x = backTopX; backRailB.y = side * inputs.backWidth / 2; backRailB.z = backTopZ;
      module Geometry.Curves.TwoPointLine backRailAx;
      backRailAx.startPoint = backRailA.point; backRailAx.endPoint = backRailB.point;
      module Geometry.Solids.RectBeam backRailRaw;
      backRailRaw.axis = backRailAx.line;
      backRailRaw.width = 0.03 m; backRailRaw.height = inputs.backThickness + 0.01 m; backRailRaw.wall = 0 m;
      module Geometry.Operations.AssignMaterial backRail;
      backRail.solid = backRailRaw.solid; backRail.material = inputs.frameColour;
      append backRail.solid to backRails;
    }

    // Headrest: a post on the back's lean line from 50 mm below the top of the back, and an accent-coloured pad whose top is at headrestTop.
    module Geometry.Points.PointXYZ headPostA;
    headPostA.x = backFootX - (backTopZ - 0.05 m - backFootZ) * sin(inputs.backTilt) / cos(inputs.backTilt);
    headPostA.y = 0 m;
    headPostA.z = backTopZ - 0.05 m;
    module Geometry.Points.PointXYZ headPostB;
    headPostB.x = backFootX - (inputs.headrestTop - inputs.headrestHeight - backFootZ) * sin(inputs.backTilt) / cos(inputs.backTilt);
    headPostB.y = 0 m;
    headPostB.z = inputs.headrestTop - inputs.headrestHeight;
    module Geometry.Curves.TwoPointLine headPostAx;
    headPostAx.startPoint = headPostA.point; headPostAx.endPoint = headPostB.point;
    module Geometry.Solids.RectBeam headPostRaw;
    headPostRaw.axis = headPostAx.line;
    headPostRaw.width = 0.03 m; headPostRaw.height = 0.012 m; headPostRaw.wall = 0 m;
    module Geometry.Operations.AssignMaterial headPost;
    headPost.solid = headPostRaw.solid; headPost.material = inputs.frameColour;
    module Geometry.Points.PointXYZ headPadB;
    headPadB.x = backFootX - (inputs.headrestTop - backFootZ) * sin(inputs.backTilt) / cos(inputs.backTilt);
    headPadB.y = 0 m;
    headPadB.z = inputs.headrestTop;
    module Geometry.Curves.TwoPointLine headPadAx;
    headPadAx.startPoint = headPostB.point; headPadAx.endPoint = headPadB.point;
    module Geometry.Solids.RectBeam headPadRaw;
    headPadRaw.axis = headPadAx.line;
    headPadRaw.width = inputs.headrestWidth; headPadRaw.height = 0.06 m; headPadRaw.wall = 0 m;
    module Geometry.Operations.AssignMaterial headPad;
    headPad.solid = headPadRaw.solid; headPad.material = inputs.accentColour;

    // 4D armrests, left (+Y) then right: a link under the seat out to armY, a post up to the pad, and an accent-coloured pad.
    let List<Solid> armLinks = [];
    let List<Solid> armPosts = [];
    let List<Solid> armPads = [];
    for each side in [1, -1] {
      module Geometry.Points.PointXYZ armLinkA;
      armLinkA.x = 0.03 m; armLinkA.y = side * 0.10 m; armLinkA.z = seatUnderside - 0.03 m;
      module Geometry.Points.PointXYZ armLinkB;
      armLinkB.x = 0.03 m; armLinkB.y = side * inputs.armY; armLinkB.z = seatUnderside - 0.03 m;
      module Geometry.Curves.TwoPointLine armLinkAx;
      armLinkAx.startPoint = armLinkA.point; armLinkAx.endPoint = armLinkB.point;
      module Geometry.Solids.RectBeam armLinkRaw;
      armLinkRaw.axis = armLinkAx.line;
      armLinkRaw.width = 0.04 m; armLinkRaw.height = 0.02 m; armLinkRaw.wall = 0 m;
      module Geometry.Operations.AssignMaterial armLink;
      armLink.solid = armLinkRaw.solid; armLink.material = inputs.frameColour;
      append armLink.solid to armLinks;
      module Geometry.Points.PointXYZ armPostTop;
      armPostTop.x = 0.03 m; armPostTop.y = side * inputs.armY; armPostTop.z = inputs.armHeight - 0.04 m;
      module Geometry.Curves.TwoPointLine armPostAx;
      armPostAx.startPoint = armLinkB.point; armPostAx.endPoint = armPostTop.point;
      module Geometry.Solids.RectBeam armPostRaw;
      armPostRaw.axis = armPostAx.line;
      armPostRaw.width = 0.045 m; armPostRaw.height = 0.02 m; armPostRaw.wall = 0 m;
      module Geometry.Operations.AssignMaterial armPost;
      armPost.solid = armPostRaw.solid; armPost.material = inputs.frameColour;
      append armPost.solid to armPosts;
      module Geometry.Points.PointXYZ armPadC;
      armPadC.x = 0.03 m - 0.14 m; armPadC.y = side * inputs.armY - 0.035 m; armPadC.z = inputs.armHeight - 0.04 m;
      module Geometry.Solids.Box armPadRaw;
      armPadRaw.corner = armPadC.point;
      armPadRaw.sizeX = 0.28 m; armPadRaw.sizeY = 0.07 m; armPadRaw.sizeZ = 0.04 m;
      module Geometry.Operations.AssignMaterial armPad;
      armPad.solid = armPadRaw.solid; armPad.material = inputs.accentColour;
      append armPad.solid to armPads;
    }
  }
}

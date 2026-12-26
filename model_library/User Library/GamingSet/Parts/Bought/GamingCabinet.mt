MT GamingCabinet {
  descriptor { version "0.1"; usage Instance; }
  about { summary "IKEA UPPSPEL drawer unit on castors, black, article 805.076.32: 40 cm wide, 50 cm deep, 58 cm high, with a small drawer on top, an open compartment, a large drawer at the bottom, a hook on the side, a high top edge with a cable hole, and castors. Overall size is from IKEA; drawer heights, wall and castor size are estimated. The front faces -Y. Colours are material names that can be changed."; }
  outputs {
    output Solid carcass source steps.carcass.solid;
    output Solid largeFront source steps.largeFront.solid;
    output Solid smallFront source steps.smallFront.solid;
    output Solid largeHandle source steps.largeHandle.solid;
    output Solid smallHandle source steps.smallHandle.solid;
    output Solid hook source steps.hook.solid;
    output List<Solid> castors source steps.castors;
  }
  parameters {
    parameter Length cabWidth domain [0.2 m,0.8 m] default 0.4 m;   // IKEA: 40 cm
    parameter Length cabDepth domain [0.2 m,0.8 m] default 0.5 m;   // IKEA: 50 cm
    parameter Length cabHeight domain [0.3 m,1 m] default 0.58 m;   // IKEA: 58 cm including the castors
    parameter Length castorHeight domain [0.02 m,0.1 m] default 0.05 m;   // estimated
    parameter Length wall domain [0.008 m,0.04 m] default 0.018 m;   // estimated
    parameter Length rimHeight domain [0.01 m,0.08 m] default 0.03 m;   // high edge around the top, estimated
    parameter Length largeDrawer domain [0.08 m,0.4 m] default 0.2 m;   // estimated
    parameter Length openCompartment domain [0.05 m,0.3 m] default 0.13 m;   // estimated
    parameter Length smallDrawer domain [0.04 m,0.25 m] default 0.1 m;   // estimated
    parameter Length gap domain [0.004 m,0.03 m] default 0.012 m;   // gap around the drawer fronts, estimated
    parameter String bodyColour default "MDF #202225";   // carcass
    parameter String frontColour default "ABS Plastic #c8102e";   // drawer fronts: IKEA Accent Red, Blue, Purple, Green, Orange, Yellow or Light Grey
    parameter String metalColour default "Steel #1b1c1e";   // handles and hook
  }

  steps {
    // Heights of the bottom of each drawer and of the open compartment, from the floor up.
    let Length largeBottom = inputs.castorHeight + inputs.wall;
    let Length openBottom = largeBottom + inputs.largeDrawer + inputs.gap;
    let Length smallBottom = openBottom + inputs.openCompartment + inputs.gap;
    // The compartment and the drawer spaces stop this far short of the back (back panel and room for cables).
    let Length backSpace = 0.07 m;

    // Carcass: a box on the castors with a recess in the top (the high edge), an open compartment in the front and a cable hole.
    module Geometry.Points.PointXYZ outerC;
    outerC.x = 0 m; outerC.y = 0 m; outerC.z = inputs.castorHeight;
    module Geometry.Solids.Box outer;
    outer.corner = outerC.point;
    outer.sizeX = inputs.cabWidth; outer.sizeY = inputs.cabDepth; outer.sizeZ = inputs.cabHeight - inputs.castorHeight;
    module Geometry.Points.PointXYZ topRecessC;
    topRecessC.x = inputs.wall; topRecessC.y = inputs.wall; topRecessC.z = inputs.cabHeight - inputs.rimHeight;
    module Geometry.Solids.Box topRecess;
    topRecess.corner = topRecessC.point;
    topRecess.sizeX = inputs.cabWidth - 2 * inputs.wall;
    topRecess.sizeY = inputs.cabDepth - 2 * inputs.wall;
    topRecess.sizeZ = inputs.rimHeight + 0.01 m;
    module Geometry.Boolean.BooleanDifference withRecess;
    withRecess.target = outer.solid; withRecess.tool = topRecess.solid;
    module Geometry.Points.PointXYZ pocketC;
    pocketC.x = inputs.wall; pocketC.y = 0 m - 0.01 m; pocketC.z = openBottom;
    module Geometry.Solids.Box pocket;
    pocket.corner = pocketC.point;
    pocket.sizeX = inputs.cabWidth - 2 * inputs.wall;
    pocket.sizeY = inputs.cabDepth - backSpace;
    pocket.sizeZ = inputs.openCompartment;
    module Geometry.Boolean.BooleanDifference withPocket;
    withPocket.target = withRecess.solid; withPocket.tool = pocket.solid;
    // Cable hole: 50 mm across, down through the floor of the recess, 60 mm in from the back.
    module Geometry.Points.PointXYZ cableHoleBottom;
    cableHoleBottom.x = inputs.cabWidth / 2; cableHoleBottom.y = inputs.cabDepth - 0.06 m; cableHoleBottom.z = inputs.cabHeight - inputs.rimHeight - 0.04 m;
    module Geometry.Points.PointXYZ cableHoleTop;
    cableHoleTop.x = inputs.cabWidth / 2; cableHoleTop.y = inputs.cabDepth - 0.06 m; cableHoleTop.z = inputs.cabHeight + 0.01 m;
    module Geometry.Curves.TwoPointLine cableHoleAxis;
    cableHoleAxis.startPoint = cableHoleBottom.point; cableHoleAxis.endPoint = cableHoleTop.point;
    module Geometry.Solids.Cylinder cableHole;
    cableHole.axis = cableHoleAxis.line; cableHole.radius = 0.025 m;
    module Geometry.Boolean.BooleanDifference withCableHole;
    withCableHole.target = withPocket.solid; withCableHole.tool = cableHole.solid;

    // The two drawers are hollow: their insides are cut out behind the fronts, a wall in from each side
    // (the drawer boxes themselves are not modelled).
    module Geometry.Points.PointXYZ largeCavityC;
    largeCavityC.x = inputs.wall; largeCavityC.y = 0 m; largeCavityC.z = largeBottom + inputs.wall;
    module Geometry.Solids.Box largeCavity;
    largeCavity.corner = largeCavityC.point;
    largeCavity.sizeX = inputs.cabWidth - 2 * inputs.wall;
    largeCavity.sizeY = inputs.cabDepth - backSpace;
    largeCavity.sizeZ = inputs.largeDrawer - 2 * inputs.wall;
    module Geometry.Boolean.BooleanDifference withLargeCavity;
    withLargeCavity.target = withCableHole.solid; withLargeCavity.tool = largeCavity.solid;
    module Geometry.Points.PointXYZ smallCavityC;
    smallCavityC.x = inputs.wall; smallCavityC.y = 0 m; smallCavityC.z = smallBottom + inputs.wall;
    module Geometry.Solids.Box smallCavity;
    smallCavity.corner = smallCavityC.point;
    smallCavity.sizeX = inputs.cabWidth - 2 * inputs.wall;
    smallCavity.sizeY = inputs.cabDepth - backSpace;
    smallCavity.sizeZ = inputs.smallDrawer - 2 * inputs.wall;
    module Geometry.Boolean.BooleanDifference withSmallCavity;
    withSmallCavity.target = withLargeCavity.solid; withSmallCavity.tool = smallCavity.solid;
    module Geometry.Operations.AssignMaterial carcass;
    carcass.solid = withSmallCavity.solid; carcass.material = inputs.bodyColour;

    // Drawer fronts (12 mm thick, a gap in from each side) and their 140 mm handles.
    module Geometry.Points.PointXYZ largeFrontC;
    largeFrontC.x = inputs.gap; largeFrontC.y = 0 m - 0.012 m; largeFrontC.z = largeBottom;
    module Geometry.Solids.Box largeFrontRaw;
    largeFrontRaw.corner = largeFrontC.point;
    largeFrontRaw.sizeX = inputs.cabWidth - 2 * inputs.gap; largeFrontRaw.sizeY = 0.012 m; largeFrontRaw.sizeZ = inputs.largeDrawer;
    module Geometry.Operations.AssignMaterial largeFront;
    largeFront.solid = largeFrontRaw.solid; largeFront.material = inputs.frontColour;
    module Geometry.Points.PointXYZ smallFrontC;
    smallFrontC.x = inputs.gap; smallFrontC.y = 0 m - 0.012 m; smallFrontC.z = smallBottom;
    module Geometry.Solids.Box smallFrontRaw;
    smallFrontRaw.corner = smallFrontC.point;
    smallFrontRaw.sizeX = inputs.cabWidth - 2 * inputs.gap; smallFrontRaw.sizeY = 0.012 m; smallFrontRaw.sizeZ = inputs.smallDrawer;
    module Geometry.Operations.AssignMaterial smallFront;
    smallFront.solid = smallFrontRaw.solid; smallFront.material = inputs.frontColour;
    module Geometry.Points.PointXYZ largeHandleC;
    largeHandleC.x = inputs.cabWidth / 2 - 0.07 m; largeHandleC.y = 0 m - 0.024 m; largeHandleC.z = largeBottom + inputs.largeDrawer - 0.05 m;
    module Geometry.Solids.Box largeHandleRaw;
    largeHandleRaw.corner = largeHandleC.point;
    largeHandleRaw.sizeX = 0.14 m; largeHandleRaw.sizeY = 0.012 m; largeHandleRaw.sizeZ = 0.016 m;
    module Geometry.Operations.AssignMaterial largeHandle;
    largeHandle.solid = largeHandleRaw.solid; largeHandle.material = inputs.metalColour;
    module Geometry.Points.PointXYZ smallHandleC;
    smallHandleC.x = inputs.cabWidth / 2 - 0.07 m; smallHandleC.y = 0 m - 0.024 m; smallHandleC.z = smallBottom + inputs.smallDrawer - 0.04 m;
    module Geometry.Solids.Box smallHandleRaw;
    smallHandleRaw.corner = smallHandleC.point;
    smallHandleRaw.sizeX = 0.14 m; smallHandleRaw.sizeY = 0.012 m; smallHandleRaw.sizeZ = 0.016 m;
    module Geometry.Operations.AssignMaterial smallHandle;
    smallHandle.solid = smallHandleRaw.solid; smallHandle.material = inputs.metalColour;

    // Hook: a 16 mm peg standing 35 mm out of the right side, near the top.
    module Geometry.Points.PointXYZ hookA;
    hookA.x = inputs.cabWidth; hookA.y = 0.08 m; hookA.z = inputs.cabHeight - 0.16 m;
    module Geometry.Points.PointXYZ hookB;
    hookB.x = inputs.cabWidth + 0.035 m; hookB.y = 0.08 m; hookB.z = inputs.cabHeight - 0.16 m;
    module Geometry.Curves.TwoPointLine hookAx;
    hookAx.startPoint = hookA.point; hookAx.endPoint = hookB.point;
    module Geometry.Solids.Cylinder hookRaw;
    hookRaw.axis = hookAx.line; hookRaw.radius = 0.008 m;
    module Geometry.Operations.AssignMaterial hook;
    hook.solid = hookRaw.solid; hook.material = inputs.metalColour;

    // Castors: four 44 mm rubber wheels under the corners, 50 mm in from the sides and 60 mm in from the front and back.
    let List<Solid> castors = [];
    for each fy in [0, 1] {
      for each fx in [0, 1] {
        module Geometry.Points.PointXYZ castorFoot;
        castorFoot.x = 0.05 m + fx * (inputs.cabWidth - 0.1 m); castorFoot.y = 0.06 m + fy * (inputs.cabDepth - 0.12 m); castorFoot.z = 0 m;
        module Geometry.Points.PointXYZ castorTop;
        castorTop.x = 0.05 m + fx * (inputs.cabWidth - 0.1 m); castorTop.y = 0.06 m + fy * (inputs.cabDepth - 0.12 m); castorTop.z = inputs.castorHeight;
        module Geometry.Curves.TwoPointLine castorAxis;
        castorAxis.startPoint = castorFoot.point; castorAxis.endPoint = castorTop.point;
        module Geometry.Solids.Cylinder castorWheel;
        castorWheel.axis = castorAxis.line; castorWheel.radius = 0.022 m;
        module Geometry.Operations.AssignMaterial castor;
        castor.solid = castorWheel.solid; castor.material = "Rubber";
        append castor.solid to castors;
      }
    }
  }
}

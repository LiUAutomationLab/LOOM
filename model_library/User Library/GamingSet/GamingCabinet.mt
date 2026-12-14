MT GamingCabinet {
  descriptor { version "0.1"; usage Instance; }
  naturalLanguage { summary "IKEA UPPSPEL drawer unit on castors, black, article 805.076.32: 40 cm wide, 50 cm deep, 58 cm high, with a small drawer on top, an open compartment, a large drawer at the bottom, a hook on the side, a high top edge with a cable hole, and castors. Overall size is from IKEA; drawer heights, wall and castor size are estimated. The front faces -Y. Colours are material names that can be changed."; }
  methodSignature {
    values configuration;
    output Solid carcass source algorithm.carcass.solid;
    output Solid largeFront source algorithm.largeFront.solid;
    output Solid smallFront source algorithm.smallFront.solid;
    output Solid largeHandle source algorithm.largeHandle.solid;
    output Solid smallHandle source algorithm.smallHandle.solid;
    output Solid hook source algorithm.hook.solid;
    output Solid castor0 source algorithm.castor_0.solid;
    output Solid castor1 source algorithm.castor_1.solid;
    output Solid castor2 source algorithm.castor_2.solid;
    output Solid castor3 source algorithm.castor_3.solid;
  }
  configuration {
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

  algorithm {
    // Carcass: a box with a recess in the top (the high edge), an open compartment in the front and a cable hole.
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
    module Geometry.Boolean.BooleanDifference carcassA;
    carcassA.target = outer.solid; carcassA.tool = topRecess.solid;
    module Geometry.Points.PointXYZ pocketC;
    pocketC.x = inputs.wall;
    pocketC.y = 0 m - 0.01 m;
    pocketC.z = inputs.castorHeight + inputs.wall + inputs.largeDrawer + inputs.gap;
    module Geometry.Solids.Box pocket;
    pocket.corner = pocketC.point;
    pocket.sizeX = inputs.cabWidth - 2 * inputs.wall;
    pocket.sizeY = inputs.cabDepth - 0.07 m;
    pocket.sizeZ = inputs.openCompartment;
    module Geometry.Boolean.BooleanDifference carcassB;
    carcassB.target = carcassA.solid; carcassB.tool = pocket.solid;
    module Geometry.Points.PointXYZ cableHoleToolA;
    cableHoleToolA.x = inputs.cabWidth / 2;
    cableHoleToolA.y = inputs.cabDepth - 0.06 m;
    cableHoleToolA.z = inputs.cabHeight - inputs.rimHeight - 0.04 m;
    module Geometry.Points.PointXYZ cableHoleToolB;
    cableHoleToolB.x = inputs.cabWidth / 2;
    cableHoleToolB.y = inputs.cabDepth - 0.06 m;
    cableHoleToolB.z = inputs.cabHeight + 0.01 m;
    module Geometry.Curves.TwoPointLine cableHoleToolAx;
    cableHoleToolAx.startPoint = cableHoleToolA.point; cableHoleToolAx.endPoint = cableHoleToolB.point;
    module Geometry.Solids.Cylinder cableHoleToolRaw;
    cableHoleToolRaw.axis = cableHoleToolAx.line; cableHoleToolRaw.radius = 0.025 m;
    module Geometry.Operations.AssignMaterial cableHoleTool;
    cableHoleTool.solid = cableHoleToolRaw.solid; cableHoleTool.material = inputs.bodyColour;
    module Geometry.Boolean.BooleanDifference carcassC;
    carcassC.target = carcassB.solid; carcassC.tool = cableHoleToolRaw.solid;
    // The two drawers are hollow: their insides are cut out behind the fronts (the drawer boxes themselves are not modelled).
    module Geometry.Points.PointXYZ largeCavityC;
    largeCavityC.x = inputs.wall; largeCavityC.y = 0 m; largeCavityC.z = inputs.castorHeight + inputs.wall + 0.018 m;
    module Geometry.Solids.Box largeCavity;
    largeCavity.corner = largeCavityC.point;
    largeCavity.sizeX = inputs.cabWidth - 2 * inputs.wall;
    largeCavity.sizeY = inputs.cabDepth - 0.07 m;
    largeCavity.sizeZ = inputs.largeDrawer - 0.036 m;
    module Geometry.Boolean.BooleanDifference carcassD;
    carcassD.target = carcassC.solid; carcassD.tool = largeCavity.solid;
    module Geometry.Points.PointXYZ smallCavityC;
    smallCavityC.x = inputs.wall;
    smallCavityC.y = 0 m;
    smallCavityC.z = inputs.castorHeight + inputs.wall + inputs.largeDrawer + inputs.gap + inputs.openCompartment + inputs.gap + 0.018 m;
    module Geometry.Solids.Box smallCavity;
    smallCavity.corner = smallCavityC.point;
    smallCavity.sizeX = inputs.cabWidth - 2 * inputs.wall;
    smallCavity.sizeY = inputs.cabDepth - 0.07 m;
    smallCavity.sizeZ = inputs.smallDrawer - 0.036 m;
    module Geometry.Boolean.BooleanDifference carcassE;
    carcassE.target = carcassD.solid; carcassE.tool = smallCavity.solid;
    module Geometry.Operations.AssignMaterial carcass;
    carcass.solid = carcassE.solid; carcass.material = inputs.bodyColour;
    // Drawer fronts and handles, then the hook on the side and four castors.
    module Geometry.Points.PointXYZ largeFrontC;
    largeFrontC.x = inputs.gap; largeFrontC.y = 0 m - 0.012 m; largeFrontC.z = inputs.castorHeight + inputs.wall;
    module Geometry.Solids.Box largeFrontRaw;
    largeFrontRaw.corner = largeFrontC.point;
    largeFrontRaw.sizeX = inputs.cabWidth - 2 * inputs.gap;
    largeFrontRaw.sizeY = 0.012 m;
    largeFrontRaw.sizeZ = inputs.largeDrawer;
    module Geometry.Operations.AssignMaterial largeFront;
    largeFront.solid = largeFrontRaw.solid; largeFront.material = inputs.frontColour;
    module Geometry.Points.PointXYZ smallFrontC;
    smallFrontC.x = inputs.gap;
    smallFrontC.y = 0 m - 0.012 m;
    smallFrontC.z = inputs.castorHeight + inputs.wall + inputs.largeDrawer + inputs.gap + inputs.openCompartment + inputs.gap;
    module Geometry.Solids.Box smallFrontRaw;
    smallFrontRaw.corner = smallFrontC.point;
    smallFrontRaw.sizeX = inputs.cabWidth - 2 * inputs.gap;
    smallFrontRaw.sizeY = 0.012 m;
    smallFrontRaw.sizeZ = inputs.smallDrawer;
    module Geometry.Operations.AssignMaterial smallFront;
    smallFront.solid = smallFrontRaw.solid; smallFront.material = inputs.frontColour;
    module Geometry.Points.PointXYZ largeHandleC;
    largeHandleC.x = inputs.cabWidth / 2 - 0.07 m;
    largeHandleC.y = 0 m - 0.024 m;
    largeHandleC.z = inputs.castorHeight + inputs.wall + inputs.largeDrawer - 0.05 m;
    module Geometry.Solids.Box largeHandleRaw;
    largeHandleRaw.corner = largeHandleC.point;
    largeHandleRaw.sizeX = 0.14 m; largeHandleRaw.sizeY = 0.012 m; largeHandleRaw.sizeZ = 0.016 m;
    module Geometry.Operations.AssignMaterial largeHandle;
    largeHandle.solid = largeHandleRaw.solid; largeHandle.material = inputs.metalColour;
    module Geometry.Points.PointXYZ smallHandleC;
    smallHandleC.x = inputs.cabWidth / 2 - 0.07 m;
    smallHandleC.y = 0 m - 0.024 m;
    smallHandleC.z = inputs.castorHeight + inputs.wall + inputs.largeDrawer + inputs.gap + inputs.openCompartment + inputs.gap + inputs.smallDrawer - 0.04 m;
    module Geometry.Solids.Box smallHandleRaw;
    smallHandleRaw.corner = smallHandleC.point;
    smallHandleRaw.sizeX = 0.14 m; smallHandleRaw.sizeY = 0.012 m; smallHandleRaw.sizeZ = 0.016 m;
    module Geometry.Operations.AssignMaterial smallHandle;
    smallHandle.solid = smallHandleRaw.solid; smallHandle.material = inputs.metalColour;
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
    module Geometry.Points.PointXYZ castor0A;
    castor0A.x = 0.05 m; castor0A.y = 0.06 m; castor0A.z = 0 m;
    module Geometry.Points.PointXYZ castor0B;
    castor0B.x = 0.05 m; castor0B.y = 0.06 m; castor0B.z = inputs.castorHeight;
    module Geometry.Curves.TwoPointLine castor0Ax;
    castor0Ax.startPoint = castor0A.point; castor0Ax.endPoint = castor0B.point;
    module Geometry.Solids.Cylinder castor0Raw;
    castor0Raw.axis = castor0Ax.line; castor0Raw.radius = 0.022 m;
    module Geometry.Operations.AssignMaterial castor_0;
    castor_0.solid = castor0Raw.solid; castor_0.material = "Rubber";
    module Geometry.Points.PointXYZ castor1A;
    castor1A.x = inputs.cabWidth - 0.05 m; castor1A.y = 0.06 m; castor1A.z = 0 m;
    module Geometry.Points.PointXYZ castor1B;
    castor1B.x = inputs.cabWidth - 0.05 m; castor1B.y = 0.06 m; castor1B.z = inputs.castorHeight;
    module Geometry.Curves.TwoPointLine castor1Ax;
    castor1Ax.startPoint = castor1A.point; castor1Ax.endPoint = castor1B.point;
    module Geometry.Solids.Cylinder castor1Raw;
    castor1Raw.axis = castor1Ax.line; castor1Raw.radius = 0.022 m;
    module Geometry.Operations.AssignMaterial castor_1;
    castor_1.solid = castor1Raw.solid; castor_1.material = "Rubber";
    module Geometry.Points.PointXYZ castor2A;
    castor2A.x = 0.05 m; castor2A.y = inputs.cabDepth - 0.06 m; castor2A.z = 0 m;
    module Geometry.Points.PointXYZ castor2B;
    castor2B.x = 0.05 m; castor2B.y = inputs.cabDepth - 0.06 m; castor2B.z = inputs.castorHeight;
    module Geometry.Curves.TwoPointLine castor2Ax;
    castor2Ax.startPoint = castor2A.point; castor2Ax.endPoint = castor2B.point;
    module Geometry.Solids.Cylinder castor2Raw;
    castor2Raw.axis = castor2Ax.line; castor2Raw.radius = 0.022 m;
    module Geometry.Operations.AssignMaterial castor_2;
    castor_2.solid = castor2Raw.solid; castor_2.material = "Rubber";
    module Geometry.Points.PointXYZ castor3A;
    castor3A.x = inputs.cabWidth - 0.05 m; castor3A.y = inputs.cabDepth - 0.06 m; castor3A.z = 0 m;
    module Geometry.Points.PointXYZ castor3B;
    castor3B.x = inputs.cabWidth - 0.05 m; castor3B.y = inputs.cabDepth - 0.06 m; castor3B.z = inputs.castorHeight;
    module Geometry.Curves.TwoPointLine castor3Ax;
    castor3Ax.startPoint = castor3A.point; castor3Ax.endPoint = castor3B.point;
    module Geometry.Solids.Cylinder castor3Raw;
    castor3Raw.axis = castor3Ax.line; castor3Raw.radius = 0.022 m;
    module Geometry.Operations.AssignMaterial castor_3;
    castor_3.solid = castor3Raw.solid; castor_3.material = "Rubber";
  }
}

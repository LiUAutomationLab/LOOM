MT GamingDesk {
  descriptor { version "0.1"; usage Instance; }
  naturalLanguage { summary "IKEA UTESPELARE gaming desk, article 805.076.27 (160 x 80 cm, height 68-78 cm): black two-part top with a slot, two trapezoid steel leg frames and a cable tray under the back. Size and height range are from IKEA; tube sections, top thickness, slot and tray are estimated from the product photo. Colours are material names that can be changed."; }
  methodSignature {
    values configuration;
    output Solid topFront source algorithm.topFront.solid;
    output Solid topBack source algorithm.topBack.solid;
    output Solid leftBar source algorithm.leftBar.solid;
    output Solid leftLegFront source algorithm.leftLegFront.solid;
    output Solid leftLegBack source algorithm.leftLegBack.solid;
    output Solid rightBar source algorithm.rightBar.solid;
    output Solid rightLegFront source algorithm.rightLegFront.solid;
    output Solid rightLegBack source algorithm.rightLegBack.solid;
    output Solid trayFloor source algorithm.trayFloor.solid;
    output Solid trayFrontLip source algorithm.trayFrontLip.solid;
    output Solid trayBackLip source algorithm.trayBackLip.solid;
  }
  configuration {
    parameter Length deskLength domain [0.8 m,2.5 m] default 1.6 m;   // IKEA: 160 cm
    parameter Length deskDepth domain [0.4 m,1.2 m] default 0.8 m;   // IKEA: 80 cm
    parameter Length deskHeight domain [0.68 m,0.78 m] default 0.73 m;   // IKEA: adjustable 68-78 cm
    parameter Length topThickness domain [0.01 m,0.06 m] default 0.025 m;   // estimated
    parameter Length slotWidth domain [0.005 m,0.1 m] default 0.02 m;   // estimated
    parameter Length backStrip domain [0.05 m,0.4 m] default 0.17 m;   // estimated
    parameter Length frameInset domain [0.02 m,0.4 m] default 0.08 m;   // estimated
    parameter Length barSpan domain [0.1 m,0.8 m] default 0.4 m;   // estimated
    parameter Length legSplay domain [0 m,0.4 m] default 0.14 m;   // estimated
    parameter Length tubeWidth domain [0.01 m,0.15 m] default 0.05 m;   // estimated
    parameter Length tubeHeight domain [0.01 m,0.15 m] default 0.03 m;   // estimated
    parameter Length tubeWall domain [0.0005 m,0.01 m] default 0.002 m;   // estimated
    parameter Length trayDrop domain [0.01 m,0.15 m] default 0.045 m;   // estimated
    parameter Length trayDepth domain [0.05 m,0.5 m] default 0.22 m;   // estimated
    parameter String topColour default "MDF #202225";   // material of the top; any name in materials.json, e.g. IKEA Accent Red
    parameter String frameColour default "Steel #1b1c1e";   // material of the leg frames
    parameter String trayColour default "Steel #2a2c30";   // material of the cable tray
  }

  algorithm {
    // Top: a front board and a narrow back strip with a slot between them, as on the photo.
    module Geometry.Points.PointXYZ topFrontC;
    topFrontC.x = 0 m; topFrontC.y = 0 m; topFrontC.z = inputs.deskHeight - inputs.topThickness;
    module Geometry.Solids.Box topFrontRaw;
    topFrontRaw.corner = topFrontC.point;
    topFrontRaw.sizeX = inputs.deskLength;
    topFrontRaw.sizeY = inputs.deskDepth - inputs.backStrip - inputs.slotWidth;
    topFrontRaw.sizeZ = inputs.topThickness;
    module Geometry.Operations.AssignMaterial topFront;
    topFront.solid = topFrontRaw.solid; topFront.material = inputs.topColour;
    module Geometry.Points.PointXYZ topBackC;
    topBackC.x = 0 m;
    topBackC.y = inputs.deskDepth - inputs.backStrip;
    topBackC.z = inputs.deskHeight - inputs.topThickness;
    module Geometry.Solids.Box topBackRaw;
    topBackRaw.corner = topBackC.point;
    topBackRaw.sizeX = inputs.deskLength; topBackRaw.sizeY = inputs.backStrip; topBackRaw.sizeZ = inputs.topThickness;
    module Geometry.Operations.AssignMaterial topBack;
    topBack.solid = topBackRaw.solid; topBack.material = inputs.topColour;
    // Two trapezoid leg frames: a top bar along the depth under the top, and two legs running out to the floor.
    module Geometry.Points.PointXYZ leftBarA;
    leftBarA.x = inputs.frameInset;
    leftBarA.y = inputs.deskDepth / 2 - inputs.barSpan / 2;
    leftBarA.z = inputs.deskHeight - inputs.topThickness - inputs.tubeHeight / 2;
    module Geometry.Points.PointXYZ leftBarB;
    leftBarB.x = inputs.frameInset;
    leftBarB.y = inputs.deskDepth / 2 + inputs.barSpan / 2;
    leftBarB.z = inputs.deskHeight - inputs.topThickness - inputs.tubeHeight / 2;
    module Geometry.Points.PointXYZ leftFootA;
    leftFootA.x = inputs.frameInset;
    leftFootA.y = inputs.deskDepth / 2 - inputs.barSpan / 2 - inputs.legSplay;
    leftFootA.z = 0.003 m;
    module Geometry.Points.PointXYZ leftFootB;
    leftFootB.x = inputs.frameInset;
    leftFootB.y = inputs.deskDepth / 2 + inputs.barSpan / 2 + inputs.legSplay;
    leftFootB.z = 0.003 m;
    module Geometry.Curves.TwoPointLine leftBarAx;
    leftBarAx.startPoint = leftBarA.point; leftBarAx.endPoint = leftBarB.point;
    module Geometry.Solids.RectBeam leftBarRaw;
    leftBarRaw.axis = leftBarAx.line;
    leftBarRaw.width = inputs.tubeWidth;
    leftBarRaw.height = inputs.tubeHeight;
    leftBarRaw.wall = inputs.tubeWall;
    module Geometry.Operations.AssignMaterial leftBar;
    leftBar.solid = leftBarRaw.solid; leftBar.material = inputs.frameColour;
    module Geometry.Curves.TwoPointLine leftLegFrontAx;
    leftLegFrontAx.startPoint = leftBarA.point; leftLegFrontAx.endPoint = leftFootA.point;
    module Geometry.Solids.RectBeam leftLegFrontRaw;
    leftLegFrontRaw.axis = leftLegFrontAx.line;
    leftLegFrontRaw.width = inputs.tubeWidth;
    leftLegFrontRaw.height = inputs.tubeHeight;
    leftLegFrontRaw.wall = inputs.tubeWall;
    module Geometry.Operations.AssignMaterial leftLegFront;
    leftLegFront.solid = leftLegFrontRaw.solid; leftLegFront.material = inputs.frameColour;
    module Geometry.Curves.TwoPointLine leftLegBackAx;
    leftLegBackAx.startPoint = leftBarB.point; leftLegBackAx.endPoint = leftFootB.point;
    module Geometry.Solids.RectBeam leftLegBackRaw;
    leftLegBackRaw.axis = leftLegBackAx.line;
    leftLegBackRaw.width = inputs.tubeWidth;
    leftLegBackRaw.height = inputs.tubeHeight;
    leftLegBackRaw.wall = inputs.tubeWall;
    module Geometry.Operations.AssignMaterial leftLegBack;
    leftLegBack.solid = leftLegBackRaw.solid; leftLegBack.material = inputs.frameColour;
    module Geometry.Points.PointXYZ rightBarA;
    rightBarA.x = inputs.deskLength - inputs.frameInset;
    rightBarA.y = inputs.deskDepth / 2 - inputs.barSpan / 2;
    rightBarA.z = inputs.deskHeight - inputs.topThickness - inputs.tubeHeight / 2;
    module Geometry.Points.PointXYZ rightBarB;
    rightBarB.x = inputs.deskLength - inputs.frameInset;
    rightBarB.y = inputs.deskDepth / 2 + inputs.barSpan / 2;
    rightBarB.z = inputs.deskHeight - inputs.topThickness - inputs.tubeHeight / 2;
    module Geometry.Points.PointXYZ rightFootA;
    rightFootA.x = inputs.deskLength - inputs.frameInset;
    rightFootA.y = inputs.deskDepth / 2 - inputs.barSpan / 2 - inputs.legSplay;
    rightFootA.z = 0.003 m;
    module Geometry.Points.PointXYZ rightFootB;
    rightFootB.x = inputs.deskLength - inputs.frameInset;
    rightFootB.y = inputs.deskDepth / 2 + inputs.barSpan / 2 + inputs.legSplay;
    rightFootB.z = 0.003 m;
    module Geometry.Curves.TwoPointLine rightBarAx;
    rightBarAx.startPoint = rightBarA.point; rightBarAx.endPoint = rightBarB.point;
    module Geometry.Solids.RectBeam rightBarRaw;
    rightBarRaw.axis = rightBarAx.line;
    rightBarRaw.width = inputs.tubeWidth;
    rightBarRaw.height = inputs.tubeHeight;
    rightBarRaw.wall = inputs.tubeWall;
    module Geometry.Operations.AssignMaterial rightBar;
    rightBar.solid = rightBarRaw.solid; rightBar.material = inputs.frameColour;
    module Geometry.Curves.TwoPointLine rightLegFrontAx;
    rightLegFrontAx.startPoint = rightBarA.point; rightLegFrontAx.endPoint = rightFootA.point;
    module Geometry.Solids.RectBeam rightLegFrontRaw;
    rightLegFrontRaw.axis = rightLegFrontAx.line;
    rightLegFrontRaw.width = inputs.tubeWidth;
    rightLegFrontRaw.height = inputs.tubeHeight;
    rightLegFrontRaw.wall = inputs.tubeWall;
    module Geometry.Operations.AssignMaterial rightLegFront;
    rightLegFront.solid = rightLegFrontRaw.solid; rightLegFront.material = inputs.frameColour;
    module Geometry.Curves.TwoPointLine rightLegBackAx;
    rightLegBackAx.startPoint = rightBarB.point; rightLegBackAx.endPoint = rightFootB.point;
    module Geometry.Solids.RectBeam rightLegBackRaw;
    rightLegBackRaw.axis = rightLegBackAx.line;
    rightLegBackRaw.width = inputs.tubeWidth;
    rightLegBackRaw.height = inputs.tubeHeight;
    rightLegBackRaw.wall = inputs.tubeWall;
    module Geometry.Operations.AssignMaterial rightLegBack;
    rightLegBack.solid = rightLegBackRaw.solid; rightLegBack.material = inputs.frameColour;
    // Cable tray under the back strip: a metal floor with a lip on each long side, hung from the top.
    module Geometry.Points.PointXYZ trayFloorC;
    trayFloorC.x = inputs.frameInset;
    trayFloorC.y = inputs.deskDepth - inputs.trayDepth - 0.02 m;
    trayFloorC.z = inputs.deskHeight - inputs.topThickness - inputs.trayDrop;
    module Geometry.Solids.Box trayFloorRaw;
    trayFloorRaw.corner = trayFloorC.point;
    trayFloorRaw.sizeX = inputs.deskLength - 2 * inputs.frameInset;
    trayFloorRaw.sizeY = inputs.trayDepth;
    trayFloorRaw.sizeZ = 0.004 m;
    module Geometry.Operations.AssignMaterial trayFloor;
    trayFloor.solid = trayFloorRaw.solid; trayFloor.material = inputs.trayColour;
    module Geometry.Points.PointXYZ trayFrontLipC;
    trayFrontLipC.x = inputs.frameInset;
    trayFrontLipC.y = inputs.deskDepth - inputs.trayDepth - 0.02 m;
    trayFrontLipC.z = inputs.deskHeight - inputs.topThickness - inputs.trayDrop;
    module Geometry.Solids.Box trayFrontLipRaw;
    trayFrontLipRaw.corner = trayFrontLipC.point;
    trayFrontLipRaw.sizeX = inputs.deskLength - 2 * inputs.frameInset;
    trayFrontLipRaw.sizeY = 0.004 m;
    trayFrontLipRaw.sizeZ = inputs.trayDrop;
    module Geometry.Operations.AssignMaterial trayFrontLip;
    trayFrontLip.solid = trayFrontLipRaw.solid; trayFrontLip.material = inputs.trayColour;
    module Geometry.Points.PointXYZ trayBackLipC;
    trayBackLipC.x = inputs.frameInset;
    trayBackLipC.y = inputs.deskDepth - inputs.trayDepth - 0.02 m + inputs.trayDepth - 0.004 m;
    trayBackLipC.z = inputs.deskHeight - inputs.topThickness - inputs.trayDrop;
    module Geometry.Solids.Box trayBackLipRaw;
    trayBackLipRaw.corner = trayBackLipC.point;
    trayBackLipRaw.sizeX = inputs.deskLength - 2 * inputs.frameInset;
    trayBackLipRaw.sizeY = 0.004 m;
    trayBackLipRaw.sizeZ = inputs.trayDrop;
    module Geometry.Operations.AssignMaterial trayBackLip;
    trayBackLip.solid = trayBackLipRaw.solid; trayBackLip.material = inputs.trayColour;
  }
}

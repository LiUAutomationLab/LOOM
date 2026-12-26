MT CantileverToolBox {
  descriptor { version "0.1"; usage Template; }
  about { summary "A steel cantilever tool box, 500 x 250 mm, one corner at the origin, long side along X. Three levels: a deep base bin, and on each long side a lower and an upper tray carried on two parallel link arms at each end. Every arm is riveted to the base, the lower tray and the upper tray, so the trays stay level while they swing up and out. openFraction moves the linkage from closed (0, the trays stacked over the base) to open (1, the trays stepped out like stairs); lidAngle opens the hinged lid of each upper tray. Each tray has divider walls for compartments of different sizes. Each lid carries half of the carry handle; closed, the two halves stand side by side, and a hasp on one lid folds over a staple on the other for a padlock. Base and trays are Shell of filleted boxes with rolled rims; each arm is a bar with round ends and three turned rivets (Revolve), riveted to the base by a RigidJoint and turned on its pivot by a RotateJoint whose stops are the closed and open poses. lowerOut, lowerUp, upperOut and upperUp tell a caller how far the trays have moved, and baseFloor, lowerFloor and upperFloor the heights of the floors (trays closed), to place their contents."; }
  outputs {
    output Solid base source steps.baseTagged.solid;
    output Solid lowerTrayFront source steps.lowFPlaced.solid;
    output Solid lowerTrayBack source steps.lowBPlaced.solid;
    output Solid upperTrayFront source steps.upFPlaced.solid;
    output Solid upperTrayBack source steps.upBPlaced.solid;
    output Solid lidFront source steps.lidFPlaced.solid;
    output Solid lidBack source steps.lidBPlaced.solid;
    output Solid handleFront source steps.handleFPlaced.solid;
    output Solid handleBack source steps.handleBPlaced.solid;
    output Solid gripFront source steps.gripFPlaced.solid;
    output Solid gripBack source steps.gripBPlaced.solid;
    output Solid hasp source steps.haspPlaced.solid;
    output Solid staple source steps.staplePlaced.solid;
    output List<Solid> arms source steps.arms;
    output List<Solid> feet source steps.feet;
    output Length lowerOut source steps.lowerOut;
    output Length lowerUp source steps.lowerUp;
    output Length upperOut source steps.upperOut;
    output Length upperUp source steps.upperUp;
    output Length baseFloor source steps.baseFloor;
    output Length lowerFloor source steps.lowerFloor;
    output Length upperFloor source steps.upperFloor;
  }
  parameters {
    parameter Real openFraction domain [0,1] default 1;
    parameter Angle lidAngle domain [0 deg,180 deg] default 105 deg;
    parameter String boxMaterial default "Steel #b4261d";
  }
  steps {
    // sizes
    let Length L = 500 mm;
    let Length W = 250 mm;
    let Length Hb = 115 mm;
    let Length wall = 2 mm;
    let Length tw = 1.5 mm;
    let Length trayH = 49.8 mm;
    let Length pitch = 50 mm;
    let Length yc = W / 2;
    let Length trayW = yc - 1 mm;

    // linkage: every arm leans in by `lean` when closed and out by `lean` when open, so a tray ends at the height it started from
    let Angle lean = 38 deg;
    let Length arm = pitch / cos(lean);
    let Length lat = arm * sin(lean);
    let Angle swing = lean * (2 * inputs.openFraction - 1);
    let Length lowerOut = arm * (sin(swing) + sin(lean));
    let Length lowerUp = arm * (cos(swing) - cos(lean));
    let Length upperOut = 2 * lowerOut;
    let Length upperUp = 2 * lowerUp;
    let Length zPivot = Hb - 18 mm;
    let Length u1 = 10 mm;
    let Length u2 = 34 mm;
    let Length zLow = Hb + 0.2 mm;
    let Length zUp = zLow + pitch;
    let Length zLid = zUp + trayH;
    let Length zPlate = zLid + 0.2 mm;
    let Length hy = W + 3.3 mm;
    let Length hz = zLid - 3.5 mm;
    // the floors the contents stand on (inside faces of the bottoms), trays closed: a caller adds lowerUp / upperUp
    let Length baseFloor = wall;
    let Length lowerFloor = zLow + tw;
    let Length upperFloor = zUp + tw;

    module Geometry.Points.PointXYZ middle;
    middle.x = L / 2; middle.y = yc; middle.z = 0 mm;

    // ---- base bin: rounded block, hollowed, drilled for the arm rivets, rolled rim on the long sides, pressed bead
    module ToolBox.Parts.Made.TbBlock baseBlock;
    baseBlock.sizeX = L; baseBlock.sizeY = W; baseBlock.sizeZ = Hb;
    module Geometry.Operations.FilletEdges baseCorners;
    baseCorners.solid = baseBlock.solid; baseCorners.radius = 8 mm; baseCorners.selector = "parallel-z";
    module Geometry.Operations.FilletEdges baseRound;
    baseRound.solid = baseCorners.solid; baseRound.radius = 5 mm; baseRound.selector = "bottom";
    module Geometry.Operations.ShellSolid baseShell;
    baseShell.solid = baseRound.solid; baseShell.thickness = wall; baseShell.open = "top";
    module ToolBox.Parts.Made.DrillAcross baseHoleA;
    baseHoleA.solid = baseShell.solid; baseHoleA.radius = 2.1 mm;
    baseHoleA.x1 = -10 mm; baseHoleA.y1 = yc + u1 + 2 * lat; baseHoleA.z1 = zPivot;
    baseHoleA.x2 = L + 10 mm; baseHoleA.y2 = yc + u1 + 2 * lat; baseHoleA.z2 = zPivot;
    module ToolBox.Parts.Made.DrillAcross baseHoleB;
    baseHoleB.solid = baseHoleA.solid; baseHoleB.radius = 2.1 mm;
    baseHoleB.x1 = -10 mm; baseHoleB.y1 = yc + u2 + 2 * lat; baseHoleB.z1 = zPivot;
    baseHoleB.x2 = L + 10 mm; baseHoleB.y2 = yc + u2 + 2 * lat; baseHoleB.z2 = zPivot;
    module ToolBox.Parts.Made.DrillAcross baseHoleC;
    baseHoleC.solid = baseHoleB.solid; baseHoleC.radius = 2.1 mm;
    baseHoleC.x1 = -10 mm; baseHoleC.y1 = yc - u1 - 2 * lat; baseHoleC.z1 = zPivot;
    baseHoleC.x2 = L + 10 mm; baseHoleC.y2 = yc - u1 - 2 * lat; baseHoleC.z2 = zPivot;
    module ToolBox.Parts.Made.DrillAcross baseHoleD;
    baseHoleD.solid = baseHoleC.solid; baseHoleD.radius = 2.1 mm;
    baseHoleD.x1 = -10 mm; baseHoleD.y1 = yc - u2 - 2 * lat; baseHoleD.z1 = zPivot;
    baseHoleD.x2 = L + 10 mm; baseHoleD.y2 = yc - u2 - 2 * lat; baseHoleD.z2 = zPivot;
    module ToolBox.Parts.Made.AddRod baseRimF;
    baseRimF.solid = baseHoleD.solid; baseRimF.radius = 3 mm;
    baseRimF.x1 = 8 mm; baseRimF.y1 = -1.2 mm; baseRimF.z1 = Hb - 3.2 mm;
    baseRimF.x2 = L - 8 mm; baseRimF.y2 = -1.2 mm; baseRimF.z2 = Hb - 3.2 mm;
    module ToolBox.Parts.Made.AddRod baseRimB;
    baseRimB.solid = baseRimF.solid; baseRimB.radius = 3 mm;
    baseRimB.x1 = 8 mm; baseRimB.y1 = W + 1.2 mm; baseRimB.z1 = Hb - 3.2 mm;
    baseRimB.x2 = L - 8 mm; baseRimB.y2 = W + 1.2 mm; baseRimB.z2 = Hb - 3.2 mm;
    module Geometry.Points.PointXYZ frontPoint;
    frontPoint.x = L / 2; frontPoint.y = 0 mm; frontPoint.z = Hb / 2;
    module Geometry.Planes.PlaneThroughPointNormal frontFace;
    frontFace.point = frontPoint.point;
    frontFace.nx = 0; frontFace.ny = -1; frontFace.nz = 0;
    module Geometry.Profiles.RoundedRectangleProfile frontBeadOutline;
    frontBeadOutline.centerX = L / 2; frontBeadOutline.centerY = 0 mm; frontBeadOutline.centerZ = Hb / 2 - 6 mm;
    frontBeadOutline.ux = 1; frontBeadOutline.uy = 0; frontBeadOutline.uz = 0;
    frontBeadOutline.vx = 0; frontBeadOutline.vy = 0; frontBeadOutline.vz = 1;
    frontBeadOutline.width = L - 110 mm;
    frontBeadOutline.height = 34 mm;
    frontBeadOutline.cornerRadius = 16 mm;
    frontBeadOutline.cornerSegments = 8;
    module Geometry.Operations.Emboss frontBead;
    frontBead.solid = baseRimB.solid;
    frontBead.profile = frontBeadOutline.profile;
    frontBead.plane = frontFace.plane;
    frontBead.height = 1.5 mm;
    module Geometry.Points.PointXYZ backPoint;
    backPoint.x = L / 2; backPoint.y = W; backPoint.z = Hb / 2;
    module Geometry.Planes.PlaneThroughPointNormal backFace;
    backFace.point = backPoint.point;
    backFace.nx = 0; backFace.ny = 1; backFace.nz = 0;
    module Geometry.Profiles.RoundedRectangleProfile backBeadOutline;
    backBeadOutline.centerX = L / 2; backBeadOutline.centerY = W; backBeadOutline.centerZ = Hb / 2 - 6 mm;
    backBeadOutline.ux = 1; backBeadOutline.uy = 0; backBeadOutline.uz = 0;
    backBeadOutline.vx = 0; backBeadOutline.vy = 0; backBeadOutline.vz = 1;
    backBeadOutline.width = L - 110 mm;
    backBeadOutline.height = 34 mm;
    backBeadOutline.cornerRadius = 16 mm;
    backBeadOutline.cornerSegments = 8;
    module Geometry.Operations.Emboss backBead;
    backBead.solid = frontBead.solid;
    backBead.profile = backBeadOutline.profile;
    backBead.plane = backFace.plane;
    backBead.height = 1.5 mm;
    module Geometry.Operations.AssignMaterial baseTagged;
    baseTagged.solid = backBead.solid;
    baseTagged.material = inputs.boxMaterial;

    // ---- tray blank (back side, closed position): the shell every tray starts from
    module ToolBox.Parts.Made.TbBlock trayBlock;
    trayBlock.x = 0 mm; trayBlock.y = yc + 1 mm; trayBlock.z = zLow;
    trayBlock.sizeX = L; trayBlock.sizeY = trayW; trayBlock.sizeZ = trayH;
    module Geometry.Operations.FilletEdges trayCorners;
    trayCorners.solid = trayBlock.solid; trayCorners.radius = 4 mm; trayCorners.selector = "parallel-z";
    module Geometry.Operations.FilletEdges trayRound;
    trayRound.solid = trayCorners.solid; trayRound.radius = 3 mm; trayRound.selector = "bottom";
    module Geometry.Operations.ShellSolid trayShell;
    trayShell.solid = trayRound.solid; trayShell.thickness = tw; trayShell.open = "top";
    module Geometry.Operations.AssignMaterial trayBlank;
    trayBlank.solid = trayShell.solid;
    trayBlank.material = inputs.boxMaterial;

    // lower tray: rivet holes and a rolled rim on the outer edge
    module ToolBox.Parts.Made.DrillAcross lowHoleA;
    lowHoleA.solid = trayBlank.solid; lowHoleA.radius = 2.1 mm;
    lowHoleA.x1 = -10 mm; lowHoleA.y1 = yc + u1 + lat; lowHoleA.z1 = zPivot + pitch;
    lowHoleA.x2 = L + 10 mm; lowHoleA.y2 = yc + u1 + lat; lowHoleA.z2 = zPivot + pitch;
    module ToolBox.Parts.Made.DrillAcross lowHoleB;
    lowHoleB.solid = lowHoleA.solid; lowHoleB.radius = 2.1 mm;
    lowHoleB.x1 = -10 mm; lowHoleB.y1 = yc + u2 + lat; lowHoleB.z1 = zPivot + pitch;
    lowHoleB.x2 = L + 10 mm; lowHoleB.y2 = yc + u2 + lat; lowHoleB.z2 = zPivot + pitch;
    module ToolBox.Parts.Made.AddRod lowShellB;
    lowShellB.solid = lowHoleB.solid; lowShellB.radius = 2.5 mm;
    lowShellB.x1 = 8 mm; lowShellB.y1 = W + 1.2 mm; lowShellB.z1 = zLow + trayH - 2.8 mm;
    lowShellB.x2 = L - 8 mm; lowShellB.y2 = W + 1.2 mm; lowShellB.z2 = zLow + trayH - 2.8 mm;
    module Geometry.Operations.MirrorSolid lowShellF;
    lowShellF.solid = lowShellB.solid; lowShellF.point = middle.point;
    lowShellF.nx = 0; lowShellF.ny = 1; lowShellF.nz = 0;

    // upper tray: rivet holes and the fixed halves of two hinges on the outer edge, each with its pin
    module Geometry.Operations.TranslateSolid upBlank;
    upBlank.solid = trayBlank.solid; upBlank.dz = pitch;
    module ToolBox.Parts.Made.DrillAcross upHoleA;
    upHoleA.solid = upBlank.solid; upHoleA.radius = 2.1 mm;
    upHoleA.x1 = -10 mm; upHoleA.y1 = yc + u1; upHoleA.z1 = zPivot + 2 * pitch;
    upHoleA.x2 = L + 10 mm; upHoleA.y2 = yc + u1; upHoleA.z2 = zPivot + 2 * pitch;
    module ToolBox.Parts.Made.DrillAcross upHoleB;
    upHoleB.solid = upHoleA.solid; upHoleB.radius = 2.1 mm;
    upHoleB.x1 = -10 mm; upHoleB.y1 = yc + u2; upHoleB.z1 = zPivot + 2 * pitch;
    upHoleB.x2 = L + 10 mm; upHoleB.y2 = yc + u2; upHoleB.z2 = zPivot + 2 * pitch;
    module ToolBox.Parts.Made.AddBlock upLeafA;
    upLeafA.solid = upHoleB.solid;
    upLeafA.x = 100.4 mm; upLeafA.y = W - 0.5 mm; upLeafA.z = hz - 3 mm;
    upLeafA.sizeX = 40 mm; upLeafA.sizeY = 3.8 mm; upLeafA.sizeZ = 5 mm;
    module ToolBox.Parts.Made.AddRod upKnuckleA;
    upKnuckleA.solid = upLeafA.solid; upKnuckleA.radius = 3 mm;
    upKnuckleA.x1 = 100.4 mm; upKnuckleA.y1 = hy; upKnuckleA.z1 = hz;
    upKnuckleA.x2 = 140.4 mm; upKnuckleA.y2 = hy; upKnuckleA.z2 = hz;
    module ToolBox.Parts.Made.AddBlock upLeafB;
    upLeafB.solid = upKnuckleA.solid;
    upLeafB.x = 359.6 mm; upLeafB.y = W - 0.5 mm; upLeafB.z = hz - 3 mm;
    upLeafB.sizeX = 40 mm; upLeafB.sizeY = 3.8 mm; upLeafB.sizeZ = 5 mm;
    module ToolBox.Parts.Made.AddRod upShellB;
    upShellB.solid = upLeafB.solid; upShellB.radius = 3 mm;
    upShellB.x1 = 359.6 mm; upShellB.y1 = hy; upShellB.z1 = hz;
    upShellB.x2 = 399.6 mm; upShellB.y2 = hy; upShellB.z2 = hz;
    // hinge pins: fixed in the tray knuckles, running through the lid knuckles
    module ToolBox.Parts.Made.AddRod upPinA;
    upPinA.solid = upShellB.solid; upPinA.radius = 1.2 mm;
    upPinA.x1 = 60 mm; upPinA.y1 = hy; upPinA.z1 = hz;
    upPinA.x2 = 140.4 mm; upPinA.y2 = hy; upPinA.z2 = hz;
    module ToolBox.Parts.Made.AddRod upPinned;
    upPinned.solid = upPinA.solid; upPinned.radius = 1.2 mm;
    upPinned.x1 = 359.6 mm; upPinned.y1 = hy; upPinned.z1 = hz;
    upPinned.x2 = 440 mm; upPinned.y2 = hy; upPinned.z2 = hz;
    module Geometry.Operations.MirrorSolid upShellF;
    upShellF.solid = upPinned.solid; upShellF.point = middle.point;
    upShellF.nx = 0; upShellF.ny = 1; upShellF.nz = 0;

    // ---- dividers. Each is a wall 1.5 mm thick that ends 6 mm below the rim and runs 0.5 mm into the walls it meets.
    // lower back tray: a long compartment and a short one
    module ToolBox.Parts.Made.AddBlock lowBDivided;
    lowBDivided.solid = lowShellB.solid;
    lowBDivided.x = 413.25 mm; lowBDivided.y = yc + 1.5 mm; lowBDivided.z = zLow + 1 mm;
    lowBDivided.sizeX = 1.5 mm; lowBDivided.sizeY = trayW - 1 mm; lowBDivided.sizeZ = trayH - 7 mm;
    // lower front tray: two long compartments
    module ToolBox.Parts.Made.AddBlock lowFDivided;
    lowFDivided.solid = lowShellF.solid;
    lowFDivided.x = 261.25 mm; lowFDivided.y = 0.5 mm; lowFDivided.z = zLow + 1 mm;
    lowFDivided.sizeX = 1.5 mm; lowFDivided.sizeY = trayW - 1 mm; lowFDivided.sizeZ = trayH - 7 mm;
    // upper back tray: four small bins (two cross walls and a long wall), and a long compartment
    module ToolBox.Parts.Made.AddBlock upBWallA;
    upBWallA.solid = upPinned.solid;
    upBWallA.x = 109.25 mm; upBWallA.y = yc + 1.5 mm; upBWallA.z = zUp + 1 mm;
    upBWallA.sizeX = 1.5 mm; upBWallA.sizeY = trayW - 1 mm; upBWallA.sizeZ = trayH - 7 mm;
    module ToolBox.Parts.Made.AddBlock upBWallB;
    upBWallB.solid = upBWallA.solid;
    upBWallB.x = 219.25 mm; upBWallB.y = yc + 1.5 mm; upBWallB.z = zUp + 1 mm;
    upBWallB.sizeX = 1.5 mm; upBWallB.sizeY = trayW - 1 mm; upBWallB.sizeZ = trayH - 7 mm;
    module ToolBox.Parts.Made.AddBlock upBDivided;
    upBDivided.solid = upBWallB.solid;
    upBDivided.x = 0.5 mm; upBDivided.y = yc + 61.25 mm; upBDivided.z = zUp + 1 mm;
    upBDivided.sizeX = 219.5 mm; upBDivided.sizeY = 1.5 mm; upBDivided.sizeZ = trayH - 7 mm;
    // upper front tray: three compartments
    module ToolBox.Parts.Made.AddBlock upFWallA;
    upFWallA.solid = upShellF.solid;
    upFWallA.x = 244.25 mm; upFWallA.y = 0.5 mm; upFWallA.z = zUp + 1 mm;
    upFWallA.sizeX = 1.5 mm; upFWallA.sizeY = trayW - 1 mm; upFWallA.sizeZ = trayH - 7 mm;
    module ToolBox.Parts.Made.AddBlock upFDivided;
    upFDivided.solid = upFWallA.solid;
    upFDivided.x = 392.25 mm; upFDivided.y = 0.5 mm; upFDivided.z = zUp + 1 mm;
    upFDivided.sizeX = 1.5 mm; upFDivided.sizeY = trayW - 1 mm; upFDivided.sizeZ = trayH - 7 mm;

    // the trays ride out and up with the arms
    module Geometry.Operations.TranslateSolid lowBPlaced;
    lowBPlaced.solid = lowBDivided.solid; lowBPlaced.dy = lowerOut; lowBPlaced.dz = lowerUp;
    module Geometry.Operations.TranslateSolid lowFPlaced;
    lowFPlaced.solid = lowFDivided.solid; lowFPlaced.dy = 0 mm - lowerOut; lowFPlaced.dz = lowerUp;
    module Geometry.Operations.TranslateSolid upBPlaced;
    upBPlaced.solid = upBDivided.solid; upBPlaced.dy = upperOut; upBPlaced.dz = upperUp;
    module Geometry.Operations.TranslateSolid upFPlaced;
    upFPlaced.solid = upFDivided.solid; upFPlaced.dy = 0 mm - upperOut; upFPlaced.dz = upperUp;

    // ---- lid of the back upper tray, closed: a plate with a lip over each end, a pressed panel and the moving halves of the hinges, bored for the pins
    module ToolBox.Parts.Made.TbBlock lidPlate;
    lidPlate.x = -1.7 mm; lidPlate.y = yc + 1 mm; lidPlate.z = zPlate;
    lidPlate.sizeX = L + 3.4 mm; lidPlate.sizeY = trayW + 5.5 mm; lidPlate.sizeZ = 1.5 mm;
    module Geometry.Operations.FilletEdges lidCorners;
    lidCorners.solid = lidPlate.solid; lidCorners.radius = 4 mm; lidCorners.selector = "parallel-z";
    module ToolBox.Parts.Made.AddBlock lidLipA;
    lidLipA.solid = lidCorners.solid;
    lidLipA.x = -1.7 mm; lidLipA.y = yc + 8 mm; lidLipA.z = zPlate - 7 mm;
    lidLipA.sizeX = 1.5 mm; lidLipA.sizeY = trayW - 14 mm; lidLipA.sizeZ = 7.3 mm;
    module ToolBox.Parts.Made.AddBlock lidLipB;
    lidLipB.solid = lidLipA.solid;
    lidLipB.x = L + 0.2 mm; lidLipB.y = yc + 8 mm; lidLipB.z = zPlate - 7 mm;
    lidLipB.sizeX = 1.5 mm; lidLipB.sizeY = trayW - 14 mm; lidLipB.sizeZ = 7.3 mm;
    module ToolBox.Parts.Made.TbBlock panelBlock;
    panelBlock.x = 40 mm; panelBlock.y = yc + 36 mm; panelBlock.z = zPlate + 1.4 mm;
    panelBlock.sizeX = L - 80 mm; panelBlock.sizeY = trayW - 48 mm; panelBlock.sizeZ = 1.3 mm;
    module Geometry.Operations.FilletEdges panelRound;
    panelRound.solid = panelBlock.solid; panelRound.radius = 10 mm; panelRound.selector = "parallel-z";
    module Geometry.Boolean.BooleanUnion lidPanelled;
    lidPanelled.target = lidLipB.solid;
    lidPanelled.tool = panelRound.solid;
    module ToolBox.Parts.Made.AddBlock lidTabA;
    lidTabA.solid = lidPanelled.solid;
    lidTabA.x = 60 mm; lidTabA.y = W + 0.4 mm; lidTabA.z = hz;
    lidTabA.sizeX = 40 mm; lidTabA.sizeY = 5.1 mm; lidTabA.sizeZ = 4 mm;
    module ToolBox.Parts.Made.AddRod lidKnuckleA;
    lidKnuckleA.solid = lidTabA.solid; lidKnuckleA.radius = 3 mm;
    lidKnuckleA.x1 = 60 mm; lidKnuckleA.y1 = hy; lidKnuckleA.z1 = hz;
    lidKnuckleA.x2 = 100 mm; lidKnuckleA.y2 = hy; lidKnuckleA.z2 = hz;
    module ToolBox.Parts.Made.AddBlock lidTabB;
    lidTabB.solid = lidKnuckleA.solid;
    lidTabB.x = 400 mm; lidTabB.y = W + 0.4 mm; lidTabB.z = hz;
    lidTabB.sizeX = 40 mm; lidTabB.sizeY = 5.1 mm; lidTabB.sizeZ = 4 mm;
    module ToolBox.Parts.Made.AddRod lidKnuckleB;
    lidKnuckleB.solid = lidTabB.solid; lidKnuckleB.radius = 3 mm;
    lidKnuckleB.x1 = 400 mm; lidKnuckleB.y1 = hy; lidKnuckleB.z1 = hz;
    lidKnuckleB.x2 = 440 mm; lidKnuckleB.y2 = hy; lidKnuckleB.z2 = hz;
    module ToolBox.Parts.Made.DrillAcross lidBoredA;
    lidBoredA.solid = lidKnuckleB.solid; lidBoredA.radius = 1.2 mm;
    lidBoredA.x1 = 60 mm; lidBoredA.y1 = hy; lidBoredA.z1 = hz;
    lidBoredA.x2 = 140.4 mm; lidBoredA.y2 = hy; lidBoredA.z2 = hz;
    module ToolBox.Parts.Made.DrillAcross lidBored;
    lidBored.solid = lidBoredA.solid; lidBored.radius = 1.2 mm;
    lidBored.x1 = 359.6 mm; lidBored.y1 = hy; lidBored.z1 = hz;
    lidBored.x2 = 440 mm; lidBored.y2 = hy; lidBored.z2 = hz;
    module Geometry.Operations.AssignMaterial lidB;
    lidB.solid = lidBored.solid;
    lidB.material = inputs.boxMaterial;

    // handle half on the lid: a bent rod on two feet, with a grip sleeve
    let Length yh = yc + 15 mm;
    let Length zt = zPlate + 1.55 mm;
    module Geometry.Points.PointXYZ h0;
    h0.x = 185 mm;
    h0.y = yh;
    h0.z = zt;
    module Geometry.Points.PointXYZ h1;
    h1.x = 185 mm;
    h1.y = yh;
    h1.z = zt + 42 mm;
    module Geometry.Points.PointXYZ h2;
    h2.x = 315 mm;
    h2.y = yh;
    h2.z = zt + 42 mm;
    module Geometry.Points.PointXYZ h3;
    h3.x = 315 mm;
    h3.y = yh;
    h3.z = zt;
    module Geometry.Curves.RoundedPolyline handlePath;
    handlePath.points = [h0.point, h1.point, h2.point, h3.point];
    handlePath.radius = 16 mm;
    module Geometry.Solids.PipeAlongCurve handleRod;
    handleRod.path = handlePath.curve;
    handleRod.radius = 4 mm;
    module ToolBox.Parts.Made.AddRod handleFootA;
    handleFootA.solid = handleRod.solid; handleFootA.radius = 8 mm;
    handleFootA.x1 = 185 mm; handleFootA.y1 = yh; handleFootA.z1 = zt;
    handleFootA.x2 = 185 mm; handleFootA.y2 = yh; handleFootA.z2 = zt + 2.5 mm;
    module ToolBox.Parts.Made.AddRod handleFootB;
    handleFootB.solid = handleFootA.solid; handleFootB.radius = 8 mm;
    handleFootB.x1 = 315 mm; handleFootB.y1 = yh; handleFootB.z1 = zt;
    handleFootB.x2 = 315 mm; handleFootB.y2 = yh; handleFootB.z2 = zt + 2.5 mm;
    module Geometry.Operations.AssignMaterial handleB;
    handleB.solid = handleFootB.solid;
    handleB.material = "Steel 4140 #c9cdd2";
    module ToolBox.Parts.Made.TbRod gripBlank;
    gripBlank.x1 = 210 mm; gripBlank.y1 = yh; gripBlank.z1 = zt + 42 mm;
    gripBlank.x2 = 290 mm; gripBlank.y2 = yh; gripBlank.z2 = zt + 42 mm;
    gripBlank.radius = 7 mm;
    module Geometry.Operations.FilletEdges gripRound;
    gripRound.solid = gripBlank.solid; gripRound.radius = 2 mm; gripRound.selector = "circular";
    module Geometry.Boolean.BooleanDifference gripSleeve;
    gripSleeve.target = gripRound.solid;
    gripSleeve.tool = handleRod.solid;
    module Geometry.Operations.AssignMaterial gripB;
    gripB.solid = gripSleeve.solid;
    gripB.material = "TPU 95A #1c1d20";

    // the front lid is the mirror image; each lid turns about its hinge, then rides with its tray
    module Geometry.Operations.MirrorSolid lidF;
    lidF.solid = lidB.solid;
    lidF.point = middle.point;
    lidF.nx = 0;
    lidF.ny = 1;
    lidF.nz = 0;
    module Geometry.Operations.MirrorSolid handleF;
    handleF.solid = handleB.solid;
    handleF.point = middle.point;
    handleF.nx = 0;
    handleF.ny = 1;
    handleF.nz = 0;
    module Geometry.Operations.MirrorSolid gripF;
    gripF.solid = gripB.solid;
    gripF.point = middle.point;
    gripF.nx = 0;
    gripF.ny = 1;
    gripF.nz = 0;
    module Geometry.Points.PointXYZ hingeB0;
    hingeB0.x = 0 mm;
    hingeB0.y = hy;
    hingeB0.z = hz;
    module Geometry.Points.PointXYZ hingeB1;
    hingeB1.x = L;
    hingeB1.y = hy;
    hingeB1.z = hz;
    module Geometry.Curves.TwoPointLine hingeB;
    hingeB.startPoint = hingeB0.point; hingeB.endPoint = hingeB1.point;
    module Geometry.Points.PointXYZ hingeF0;
    hingeF0.x = 0 mm;
    hingeF0.y = W - hy;
    hingeF0.z = hz;
    module Geometry.Points.PointXYZ hingeF1;
    hingeF1.x = L;
    hingeF1.y = W - hy;
    hingeF1.z = hz;
    module Geometry.Curves.TwoPointLine hingeF;
    hingeF.startPoint = hingeF0.point; hingeF.endPoint = hingeF1.point;

    module Geometry.Operations.RotateSolid lidBOpen;
    lidBOpen.solid = lidB.solid; lidBOpen.axis = hingeB.line; lidBOpen.angle = 0 deg - inputs.lidAngle;
    module Geometry.Operations.TranslateSolid lidBPlaced;
    lidBPlaced.solid = lidBOpen.solid; lidBPlaced.dy = upperOut; lidBPlaced.dz = upperUp;
    module Geometry.Operations.RotateSolid handleBOpen;
    handleBOpen.solid = handleB.solid; handleBOpen.axis = hingeB.line; handleBOpen.angle = 0 deg - inputs.lidAngle;
    module Geometry.Operations.TranslateSolid handleBPlaced;
    handleBPlaced.solid = handleBOpen.solid; handleBPlaced.dy = upperOut; handleBPlaced.dz = upperUp;
    module Geometry.Operations.RotateSolid gripBOpen;
    gripBOpen.solid = gripB.solid; gripBOpen.axis = hingeB.line; gripBOpen.angle = 0 deg - inputs.lidAngle;
    module Geometry.Operations.TranslateSolid gripBPlaced;
    gripBPlaced.solid = gripBOpen.solid; gripBPlaced.dy = upperOut; gripBPlaced.dz = upperUp;

    module Geometry.Operations.RotateSolid lidFOpen;
    lidFOpen.solid = lidF.solid; lidFOpen.axis = hingeF.line; lidFOpen.angle = inputs.lidAngle;
    module Geometry.Operations.TranslateSolid lidFPlaced;
    lidFPlaced.solid = lidFOpen.solid; lidFPlaced.dy = 0 mm - upperOut; lidFPlaced.dz = upperUp;
    module Geometry.Operations.RotateSolid handleFOpen;
    handleFOpen.solid = handleF.solid; handleFOpen.axis = hingeF.line; handleFOpen.angle = inputs.lidAngle;
    module Geometry.Operations.TranslateSolid handleFPlaced;
    handleFPlaced.solid = handleFOpen.solid; handleFPlaced.dy = 0 mm - upperOut; handleFPlaced.dz = upperUp;
    module Geometry.Operations.RotateSolid gripFOpen;
    gripFOpen.solid = gripF.solid; gripFOpen.axis = hingeF.line; gripFOpen.angle = inputs.lidAngle;
    module Geometry.Operations.TranslateSolid gripFPlaced;
    gripFPlaced.solid = gripFOpen.solid; gripFPlaced.dy = 0 mm - upperOut; gripFPlaced.dz = upperUp;

    // ---- padlock hasp: a staple on the back lid, and on the front lid a slotted plate that folds over it when the box is shut
    // (drawn folded back on its own lid). Both ride with their lids.
    module ToolBox.Parts.Made.TbBlock stapleBlock;
    stapleBlock.x = 248 mm; stapleBlock.y = yc + 4 mm; stapleBlock.z = zPlate + 1.55 mm;
    stapleBlock.sizeX = 4 mm; stapleBlock.sizeY = 10 mm; stapleBlock.sizeZ = 10.5 mm;
    module Geometry.Operations.FilletEdges stapleRound;
    stapleRound.solid = stapleBlock.solid; stapleRound.radius = 1.5 mm; stapleRound.selector = "top";
    module ToolBox.Parts.Made.DrillAcross stapleEye;
    stapleEye.solid = stapleRound.solid; stapleEye.radius = 3 mm;
    stapleEye.x1 = 240 mm; stapleEye.y1 = yc + 9 mm; stapleEye.z1 = zPlate + 7 mm;
    stapleEye.x2 = 260 mm; stapleEye.y2 = yc + 9 mm; stapleEye.z2 = zPlate + 7 mm;
    module Geometry.Operations.AssignMaterial stapleTagged;
    stapleTagged.solid = stapleEye.solid; stapleTagged.material = "Steel #a9b0b8";
    module Geometry.Operations.RotateSolid stapleOpen;
    stapleOpen.solid = stapleTagged.solid; stapleOpen.axis = hingeB.line; stapleOpen.angle = 0 deg - inputs.lidAngle;
    module Geometry.Operations.TranslateSolid staplePlaced;
    staplePlaced.solid = stapleOpen.solid; staplePlaced.dy = upperOut; staplePlaced.dz = upperUp;
    module ToolBox.Parts.Made.TbBlock haspPlate;
    haspPlate.x = 238 mm; haspPlate.y = yc - 34 mm; haspPlate.z = zPlate + 1.55 mm;
    haspPlate.sizeX = 24 mm; haspPlate.sizeY = 28 mm; haspPlate.sizeZ = 1.6 mm;
    module Geometry.Operations.FilletEdges haspRound;
    haspRound.solid = haspPlate.solid; haspRound.radius = 4 mm; haspRound.selector = "parallel-z";
    module ToolBox.Parts.Made.TbBlock haspSlot;
    haspSlot.x = 247.7 mm; haspSlot.y = yc - 24 mm; haspSlot.z = zPlate + 1 mm;
    haspSlot.sizeX = 4.6 mm; haspSlot.sizeY = 13 mm; haspSlot.sizeZ = 3 mm;
    module Geometry.Boolean.BooleanDifference haspSlotted;
    haspSlotted.target = haspRound.solid; haspSlotted.tool = haspSlot.solid;
    module ToolBox.Parts.Made.AddRod haspBarrel;
    haspBarrel.solid = haspSlotted.solid; haspBarrel.radius = 1.9 mm;
    haspBarrel.x1 = 238 mm; haspBarrel.y1 = yc - 5.5 mm; haspBarrel.z1 = zPlate + 3.45 mm;
    haspBarrel.x2 = 262 mm; haspBarrel.y2 = yc - 5.5 mm; haspBarrel.z2 = zPlate + 3.45 mm;
    module Geometry.Operations.AssignMaterial haspTagged;
    haspTagged.solid = haspBarrel.solid; haspTagged.material = "Steel #a9b0b8";
    module Geometry.Operations.RotateSolid haspOpen;
    haspOpen.solid = haspTagged.solid; haspOpen.axis = hingeF.line; haspOpen.angle = inputs.lidAngle;
    module Geometry.Operations.TranslateSolid haspPlaced;
    haspPlaced.solid = haspOpen.solid; haspPlaced.dy = 0 mm - upperOut; haspPlaced.dz = upperUp;

    // ---- link arm: a flat bar with round ends, drawn upright with its base pivot at the origin, and three rivets turned on one section.
    // A rivet has a domed head outside the bar, a spacer between bar and wall, a shank through the wall and a flat head inside.
    module Geometry.Planes.StandardPlane endPlane;
    endPlane.orientation = "YZ";
    module Geometry.Sketches.Sketch armOutline;
    armOutline.plane = endPlane.plane;
    armOutline.entities = [
      "point o1 0mm 0mm fixed",
      "point o2 0mm 126.9mm",
      "point a -5mm 0mm fixed",
      "point b 5mm 0mm fixed",
      "point c 5mm 126.9mm",
      "point d -5mm 126.9mm",
      "arc low o1 a b",
      "line right b c",
      "arc high o2 c d",
      "line left d a",
      "dim dy O o2 #0",
      "dim dy O c #0",
      "dim dy O d #0",
      "dim dx O o2 0",
      "dim dx O c 5mm"
    ];
    armOutline.dimensions = [2 * arm];
    module Geometry.Solids.ExtrudeClosedProfile armBar;
    armBar.profile = armOutline.profile;
    armBar.plane = armOutline.plane;
    armBar.distance = 2 mm;
    module Geometry.Operations.TranslateSolid armBarPlaced;
    armBarPlaced.solid = armBar.solid; armBarPlaced.dx = -3.5 mm;
    module Geometry.Planes.StandardPlane frontPlane;
    frontPlane.orientation = "XZ";
    module Geometry.Sketches.Sketch rivetSection;
    rivetSection.plane = frontPlane.plane;
    rivetSection.entities = [
      "point r0 -5.3mm 0mm",
      "point r1 -5.3mm 2.5mm",
      "point r2 -4.6mm 4mm",
      "point r3 -3.4mm 4.5mm",
      "point r4 -3.4mm 3mm",
      "point r5 -1.6mm 3mm",
      "point r6 -1.6mm 4mm",
      "point r7 -0.1mm 4mm",
      "point r8 -0.1mm 1.8mm",
      "point r9 2.1mm 1.8mm",
      "point r10 2.1mm 3.2mm",
      "point r11 3.1mm 3.2mm",
      "point r12 3.1mm 0mm",
      "line l0 r0 r1",
      "line l1 r1 r2",
      "line l2 r2 r3",
      "line l3 r3 r4",
      "line l4 r4 r5",
      "line l5 r5 r6",
      "line l6 r6 r7",
      "line l7 r7 r8",
      "line l8 r8 r9",
      "line l9 r9 r10",
      "line l10 r10 r11",
      "line l11 r11 r12",
      "line l12 r12 r0",
      "axis spin r0 r12"
    ];
    module Geometry.Solids.RevolveProfile rivet;
    rivet.profile = rivetSection.profile;
    rivet.axis = rivetSection.axis;
    module Geometry.Operations.TranslateSolid rivetMid;
    rivetMid.solid = rivet.solid; rivetMid.dz = arm;
    module Geometry.Operations.TranslateSolid rivetTop;
    rivetTop.solid = rivet.solid; rivetTop.dz = 2 * arm;
    module Geometry.Boolean.BooleanUnion armOne;
    armOne.target = armBarPlaced.solid; armOne.tool = rivet.solid;
    module Geometry.Boolean.BooleanUnion armTwo;
    armTwo.target = armOne.solid; armTwo.tool = rivetMid.solid;
    module Geometry.Boolean.BooleanUnion armThree;
    armThree.target = armTwo.solid; armThree.tool = rivetTop.solid;
    module Geometry.Operations.AssignMaterial armLeft;
    armLeft.solid = armThree.solid;
    armLeft.material = "Steel #a9b0b8";
    module Geometry.Operations.MirrorSolid armRight;
    armRight.solid = armLeft.solid;
    armRight.point = middle.point;
    armRight.nx = 1;
    armRight.ny = 0;
    armRight.nz = 0;

    // the arms on their rivets: each pair (left and right end) is riveted to the base at one of four pivot lines along X, then turns on it.
    // The back arms lean out to the back (-swing), the front ones to the front (+swing); the stops are the closed and open poses (+/- lean).
    module Geometry.Points.PointXYZ armFoot;
    armFoot.x = 0 mm; armFoot.y = 0 mm; armFoot.z = 0 mm;
    let List<Length> pivotYs = [yc + u1 + 2 * lat, yc + u2 + 2 * lat, yc - u1 - 2 * lat, yc - u2 - 2 * lat];
    let List<Angle> armSwings = [0 deg - swing, 0 deg - swing, swing, swing];
    let List<Solid> leftArms = [];
    let List<Solid> rightArms = [];
    for each i in range(4) {
      module Geometry.Points.PointXYZ pivot;
      pivot.x = 0 mm; pivot.y = pivotYs[i]; pivot.z = zPivot;
      module Geometry.Points.PointXYZ pivotEnd;
      pivotEnd.x = L; pivotEnd.y = pivotYs[i]; pivotEnd.z = zPivot;
      module Geometry.Curves.TwoPointLine pivotLine;
      pivotLine.startPoint = pivot.point; pivotLine.endPoint = pivotEnd.point;
      module Geometry.Joints.JointOrigin pivotSeat;   // the rivet hole in the base's end wall, its axis along X
      pivotSeat.solid = baseTagged.solid; pivotSeat.at = pivot.point; pivotSeat.name = "pivot";
      pivotSeat.nx = 1; pivotSeat.ny = 0; pivotSeat.nz = 0;
      module Geometry.Joints.RigidJoint armOnBase;
      armOnBase.solids = [armLeft.solid, armRight.solid]; armOnBase.parent = pivotSeat.solid;
      armOnBase.fromPoint = armFoot.point; armOnBase.fromNx = 1; armOnBase.fromNy = 0; armOnBase.fromNz = 0;
      armOnBase.toPoint = pivotSeat.point; armOnBase.toNx = 1; armOnBase.toNy = 0; armOnBase.toNz = 0;
      module Geometry.Joints.RotateJoint armSwing;
      armSwing.solids = armOnBase.solids; armSwing.axis = pivotLine.line;
      armSwing.angle = armSwings[i]; armSwing.angleMin = 0 deg - lean; armSwing.angleMax = lean;
      append armSwing.posed[0] to leftArms;
      append armSwing.posed[1] to rightArms;
    }
    let List<Solid> arms = [leftArms[0], leftArms[1], rightArms[0], rightArms[1], leftArms[2], leftArms[3], rightArms[2], rightArms[3]];

    // ---- feet: one rubber foot under a corner, repeated along the length and across the width
    module ToolBox.Parts.Made.TbTaper footCone;
    footCone.x1 = 45 mm; footCone.y1 = 45 mm; footCone.z1 = -6 mm;
    footCone.x2 = 45 mm; footCone.y2 = 45 mm; footCone.z2 = 0 mm;
    footCone.radiusStart = 10 mm; footCone.radiusEnd = 12 mm;
    module Geometry.Operations.AssignMaterial footTagged;
    footTagged.solid = footCone.solid;
    footTagged.material = "Rubber";
    module Geometry.Operations.LinearPattern footRow;
    footRow.solid = footTagged.solid;
    footRow.dx = L - 90 mm; footRow.dy = 0 mm; footRow.dz = 0 mm;
    footRow.count = 2;
    let List<Solid> feet = [];
    for each foot in footRow.solids {
      module Geometry.Operations.LinearPattern footPair;
      footPair.solid = foot;
      footPair.dx = 0 mm; footPair.dy = W - 90 mm; footPair.dz = 0 mm;
      footPair.count = 2;
      for each copy in footPair.solids { append copy to feet; }
    }
  }
}

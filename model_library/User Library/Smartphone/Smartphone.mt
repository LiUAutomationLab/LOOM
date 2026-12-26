MT Smartphone {
  descriptor { version "0.5"; usage Instance; }
  about { summary "Smartphone built from Apple's published iPhone 17 Pro dimensional drawing (same 150.01 x 71.85 x 8.75 mm body, 6.3 in 2622x1206 display): rounded unibody, Action / volume buttons, SIM tray, side button and flush Camera Control at their drawn positions, USB-C opening 9.00 x 3.14 with ten dia 1.06 ports and two dia 1.50 screws, full-width aluminium plateau (2.55 mm) with three dia 16.20 lens rings at drawn centres, recessed camera glass (1.88 mm), flash, rear sensor and mic, inset Ceramic Shield back glass. The plateau runs straight out to both sides; the front has a 1.0 mm aluminium rim, a black border round the 66.57 x 144.73 screen, the Dynamic Island with its lens, an original lit wallpaper, and four antenna bands (positions estimated). The back glass carries a pear logo. Internals follow iPhone 17 Pro teardowns and are estimates. bodyWidth, bodyHeight and bodyThickness size the unibody, its cut-outs, the screen and display stack, and everything placed against a side, the top or the front; the camera plateau, buttons and internals keep their drawn distances from the bottom-left corner. Set bodyMaterial/glassMaterial to a Black, Silver, Glacier or Burgundy pair. Metres; x width (action-button side at 0), y bottom (USB-C) to top, z back to front (+z is the screen)."; }
  outputs {
    output List<Solid> enclosure source steps.enclosure;
    output List<Solid> display source steps.display;
    output List<Solid> screen source steps.screenFace.pieces;
    output List<Solid> front source steps.front;
    output List<Solid> rearCamera source steps.rearCamera;
    output List<Solid> battery source steps.battery;
    output List<Solid> logic source steps.logic;
    output List<Solid> rf source steps.rf;
    output List<Solid> thermal source steps.thermal;
    output List<Solid> audio source steps.audio;
    output List<Solid> haptics source steps.haptics;
    output List<Solid> charging source steps.charging;
    output List<Solid> buttons source steps.buttons;
    output List<Solid> ports source steps.ports;
    output List<Solid> sensors source steps.sensors;
    output List<Solid> fasteners source steps.fasteners;
    output List<Solid> connectors source steps.connectors;
  }
  parameters {
    // Body size from Apple's drawing: 71.85 wide, 150.01 tall, 8.75 thick (the camera plateau adds 2.55 behind)
    parameter Length bodyWidth domain [0.065 m,0.08 m] default 0.071850 m;
    parameter Length bodyHeight domain [0.14 m,0.165 m] default 0.150010 m;
    parameter Length bodyThickness domain [0.008 m,0.0095 m] default 0.008750 m;
    parameter Length cornerRadius domain [0.008 m,0.016 m] default 0.013000 m;
    // Finish: Black, Silver, Glacier or Burgundy - set both to the matching pair, e.g. "Aluminium 7075 #a7b7c8" + "Glass #b9c7d5".
    parameter String bodyMaterial default "Aluminium 7075 #5b2638";
    parameter String glassMaterial default "Glass #6a3144";
  }
  steps {
    // ---- body size: everything placed against a side, the top or the front follows these
    let Length bodyW = inputs.bodyWidth;
    let Length bodyH = inputs.bodyHeight;
    let Length bodyT = inputs.bodyThickness;
    let Length cx = bodyW / 2;
    let Length cy = bodyH / 2;
    let Length cz = bodyT / 2;
    let Length islandY = bodyH - 0.00799 m;              // Dynamic Island / TrueDepth centre line, 7.99 below the top
    let Length magsafeY = 0.07227 m;                     // MagSafe coil centre
    // materials used many times
    let String epoxy = "Epoxy Resin #17181b";
    let String sapphire = "Sapphire #0e1218";
    let String kapton = "Polyimide Kapton #c98a1f";
    let String steel304 = "Stainless Steel 304 #b2b6bb";
    let String meshSteel = "Stainless Steel 304 #2b2d31";
    let String magnet = "Neodymium Magnet NdFeB #6f7378";
    let String blackGlass = "Glass #07080a";

    // ---- unibody envelope: one outer shape for body and camera plateau, so they meet without a step
    // round the back edge, fill the plateau zone (y above 101.81, z -2.55 to +2.6) so the side walls run straight from the plateau
    // into the frame, round the plateau's back edge (1.6) and the front edge (1.4, which with the 1.0 rim brings the frame up flush
    // with the glass), then split it at z = 0 into the frame (rimmed) and the plateau (plateauShape).
    module Smartphone.Parts.Made.Slab outer;
    outer.cx = cx;
    outer.cy = cy;
    outer.z = 0 m;
    outer.width = bodyW;
    outer.height = bodyH;
    outer.radius = inputs.cornerRadius;
    outer.thickness = bodyT;
    outer.material = inputs.bodyMaterial;
    module Geometry.Operations.FilletEdges backRound;
    backRound.solid = outer.solid;
    backRound.radius = 0.002600 m;
    backRound.selector = "bottom";
    module Smartphone.Parts.Made.Slab plateauFill;
    plateauFill.cx = cx;
    plateauFill.cy = cy;
    plateauFill.z = -0.002550 m;
    plateauFill.width = bodyW;
    plateauFill.height = bodyH;
    plateauFill.radius = inputs.cornerRadius;
    plateauFill.thickness = 0.005150 m;
    plateauFill.material = inputs.bodyMaterial;
    module Smartphone.Parts.Made.Block plateauBelow;
    plateauBelow.x = -0.001000 m;
    plateauBelow.y = -0.001000 m;
    plateauBelow.z = -0.004000 m;
    plateauBelow.sx = bodyW + 0.002 m;
    plateauBelow.sy = 0.102810 m;
    plateauBelow.sz = 0.008000 m;
    module Geometry.Boolean.BooleanDifference plateauZone;
    plateauZone.target = plateauFill.solid;
    plateauZone.tool = plateauBelow.solid;
    module Geometry.Boolean.BooleanUnion envelopeJoin;
    envelopeJoin.target = backRound.solid;
    envelopeJoin.tool = plateauZone.solid;
    module Geometry.Operations.FilletEdges envelopeBack;
    envelopeBack.solid = envelopeJoin.solid;
    envelopeBack.radius = 0.001600 m;
    envelopeBack.selector = "bottom";
    module Geometry.Operations.FilletEdges envelope;
    envelope.solid = envelopeBack.solid;
    envelope.radius = 0.001400 m;
    envelope.selector = "top";
    module Smartphone.Parts.Made.Block behindBack;
    behindBack.x = -0.001000 m;
    behindBack.y = -0.001000 m;
    behindBack.z = -0.004000 m;
    behindBack.sx = bodyW + 0.002 m;
    behindBack.sy = bodyH + 0.002 m;
    behindBack.sz = 0.004000 m;
    module Geometry.Boolean.BooleanDifference rimmed;
    rimmed.target = envelope.solid;
    rimmed.tool = behindBack.solid;
    module Geometry.Boolean.BooleanIntersection plateauShape;
    plateauShape.target = envelope.solid;
    plateauShape.tool = behindBack.solid;

    // ---- every cut in the frame, gathered in shellCuts and taken out in one step (housing)
    let List<Solid> shellCuts = [];
    // core: cored from the front, leaving 0.8 mm floor and 1.3 mm walls; a 1.0 mm rim step for the cover glass
    module Smartphone.Parts.Made.Slab coreMain;
    coreMain.cx = cx;
    coreMain.cy = cy;
    coreMain.z = 0.000800 m;
    coreMain.width = bodyW - 0.0026 m;
    coreMain.height = bodyH - 0.0026 m;
    coreMain.radius = inputs.cornerRadius - 0.001300 m;
    coreMain.thickness = bodyT - 0.00165 m;
    module Smartphone.Parts.Made.Slab coreFront;
    coreFront.cx = cx;
    coreFront.cy = cy;
    coreFront.z = bodyT - 0.0009 m;
    coreFront.width = bodyW - 0.002 m;
    coreFront.height = bodyH - 0.002 m;
    coreFront.radius = inputs.cornerRadius - 0.001000 m;
    coreFront.thickness = 0.001200 m;
    append coreFront.solid to shellCuts;
    // back openings: the back-glass window and the camera window in the plateau
    module Smartphone.Parts.Made.Slab glassWindow;
    glassWindow.cx = cx;
    glassWindow.cy = 0.051955 m;
    glassWindow.z = -0.000200 m;
    glassWindow.width = bodyW - 0.00795 m;
    glassWindow.height = 0.098110 m;
    glassWindow.radius = inputs.cornerRadius - 0.003500 m;
    glassWindow.thickness = 0.001000 m;
    append glassWindow.solid to shellCuts;
    module Smartphone.Parts.Made.Slab cameraWindow;
    cameraWindow.cx = cx;
    cameraWindow.cy = 0.125760 m;
    cameraWindow.z = -0.000200 m;
    cameraWindow.width = bodyW - 0.00915 m;
    cameraWindow.height = 0.037500 m;
    cameraWindow.radius = 0.007500 m;
    cameraWindow.thickness = 0.001000 m;
    append cameraWindow.solid to shellCuts;
    // bottom edge: USB-C opening 9.00 x 3.14, then two rows of five dia 1.06 ports either side, 2.255 pitch
    module Smartphone.Parts.Made.PillY usbcOpening;
    usbcOpening.cx = cx;
    usbcOpening.start = -0.000200 m;
    usbcOpening.cz = cz;
    usbcOpening.length = 0.009000 m;
    usbcOpening.height = 0.003140 m;
    usbcOpening.depth = 0.003400 m;
    append usbcOpening.solid to shellCuts;
    let Length portOuterOffset = 0.020525 m;            // outermost port from the centre line
    let Length portPitch = 0.002255 m;
    for each side in [-1, 1] {
      for each k in range(5) {
        module Smartphone.Parts.Made.Rod portHole;
        portHole.x1 = cx + side * (portOuterOffset - k * portPitch);
        portHole.y1 = -0.000200 m;
        portHole.z1 = cz;
        portHole.x2 = cx + side * (portOuterOffset - k * portPitch);
        portHole.y2 = 0.001600 m;
        portHole.z2 = cz;
        portHole.radius = 0.000530 m;
        append portHole.solid to shellCuts;
      }
    }
    // wells for the two bottom pentalobe screws (dia 1.50), 6.925 either side of the centre line
    let Length screwOffset = 0.006925 m;
    for each side in [-1, 1] {
      module Smartphone.Parts.Made.Rod screwWell;
      screwWell.x1 = cx + side * screwOffset;
      screwWell.y1 = -0.000200 m;
      screwWell.z1 = cz;
      screwWell.x2 = cx + side * screwOffset;
      screwWell.y2 = 0.001300 m;
      screwWell.z2 = cz;
      screwWell.radius = 0.000750 m;
      append screwWell.solid to shellCuts;
    }
    // earpiece receiver slot under the top of the cover glass
    module Smartphone.Parts.Made.Block receiverSlot;
    receiverSlot.x = cx - 0.01369 m;
    receiverSlot.y = bodyH - 0.0017 m;
    receiverSlot.z = bodyT - 0.0016 m;
    receiverSlot.sx = 0.027380 m;
    receiverSlot.sy = 0.002000 m;
    receiverSlot.sz = 0.000700 m;
    append receiverSlot.solid to shellCuts;

    // ---- side buttons and their recesses, one row per button in this order:
    // Action button, volume up, volume down, SIM tray (left side, x = 0); side button, Camera Control (right side)
    // each recess is the button grown 0.3 mm in length and height, 1.2 mm deep
    let List<Length> buttonY = [0.115730 m, 0.101580 m, 0.087380 m, 0.035820 m, 0.094480 m, 0.051610 m];
    let List<Length> buttonLength = [0.006900 m, 0.011200 m, 0.011200 m, 0.016100 m, 0.017700 m, 0.017100 m];
    let List<Length> buttonHeight = [0.002660 m, 0.002660 m, 0.002660 m, 0.002560 m, 0.002660 m, 0.003030 m];
    let List<Length> buttonDepth = [0.001550 m, 0.001550 m, 0.001550 m, 0.001100 m, 0.001550 m, 0.001100 m];
    let List<Length> buttonStart = [-0.00045 m, -0.00045 m, -0.00045 m, 0 m, bodyW - 0.0011 m, bodyW - 0.0011 m];
    let List<Length> recessStart = [-0.0001 m, -0.0001 m, -0.0001 m, -0.0001 m, bodyW - 0.0011 m, bodyW - 0.0011 m];
    let List<String> buttonMaterial = [inputs.bodyMaterial, inputs.bodyMaterial, inputs.bodyMaterial, inputs.bodyMaterial, inputs.bodyMaterial, sapphire];
    let List<Solid> buttons = [];
    for each b in range(6) {
      module Smartphone.Parts.Made.PillX recess;
      recess.start = recessStart[b];
      recess.cy = buttonY[b];
      recess.cz = cz;
      recess.length = buttonLength[b] + 0.0003 m;
      recess.height = buttonHeight[b] + 0.0003 m;
      recess.depth = 0.001200 m;
      append recess.solid to shellCuts;
      module Smartphone.Parts.Made.PillX button;
      button.start = buttonStart[b];
      button.cy = buttonY[b];
      button.cz = cz;
      button.length = buttonLength[b];
      button.height = buttonHeight[b];
      button.depth = buttonDepth[b];
      button.material = buttonMaterial[b];
      append button.solid to buttons;
    }

    // ---- antenna bands: 0.8 mm plastic-filled breaks in the aluminium, 0.4 mm deep, wrapping the side wall over both edge fillets.
    // Apple does not draw them; the positions (16 mm from the bottom, 16 mm from the top, both sides) are estimates clear of every button.
    let List<Solid> bands = [];
    for each bandX in [-0.0002 m, bodyW - 0.0004 m] {
      for each bandY in [0.0156 m, bodyH - 0.0164 m] {
        module Smartphone.Parts.Made.Block bandBox;
        bandBox.x = bandX;
        bandBox.y = bandY;
        bandBox.z = -0.000100 m;
        bandBox.sx = 0.000600 m;
        bandBox.sy = 0.000800 m;
        bandBox.sz = bodyT + 0.0002 m;
        append bandBox.solid to shellCuts;
        module Geometry.Boolean.BooleanIntersection bandShape;
        bandShape.target = rimmed.solid;
        bandShape.tool = bandBox.solid;
        module Geometry.Operations.AssignMaterial band;
        band.solid = bandShape.solid;
        band.material = "Polycarbonate #3b3d42";
        append band.solid to bands;
      }
    }
    module Geometry.Boolean.BooleanDifference housingCut;
    housingCut.target = rimmed.solid;
    housingCut.tool = coreMain.solid;
    housingCut.tools = steps.shellCuts;
    module Geometry.Operations.AssignMaterial housing;
    housing.solid = housingCut.solid;
    housing.material = inputs.bodyMaterial;

    // ---- camera plateau: hollow aluminium tray 2.55 mm high, full width, with the camera glass recessed to 1.88 mm
    // the plateau is the part of the shared envelope behind z = 0, so it meets the frame exactly; its back edge is rounded 1.6
    // hollowed by a pocket inset 1.2 mm on every side (a shell offset cannot follow the rounded back edge); thinnest wall about 1.0 mm at that edge
    module Smartphone.Parts.Made.Slab plateauHollow;
    plateauHollow.cx = cx;
    plateauHollow.cy = cy;
    plateauHollow.z = -0.001350 m;
    plateauHollow.width = bodyW - 0.0024 m;
    plateauHollow.height = bodyH - 0.0024 m;
    plateauHollow.radius = inputs.cornerRadius - 0.001200 m;
    plateauHollow.thickness = 0.001450 m;
    module Smartphone.Parts.Made.Block plateauHollowBelow;
    plateauHollowBelow.x = -0.001000 m;
    plateauHollowBelow.y = -0.001000 m;
    plateauHollowBelow.z = -0.004000 m;
    plateauHollowBelow.sx = bodyW + 0.002 m;
    plateauHollowBelow.sy = 0.104010 m;
    plateauHollowBelow.sz = 0.008000 m;
    module Geometry.Boolean.BooleanDifference plateauHollowZone;
    plateauHollowZone.target = plateauHollow.solid;
    plateauHollowZone.tool = plateauHollowBelow.solid;
    module Geometry.Boolean.BooleanDifference plateauTray;
    plateauTray.target = plateauShape.solid;
    plateauTray.tool = plateauHollowZone.solid;
    module Smartphone.Parts.Made.Slab plateauPocket;
    plateauPocket.cx = cx;
    plateauPocket.cy = 0.125760 m;
    plateauPocket.z = -0.002700 m;
    plateauPocket.width = bodyW - 0.00915 m;
    plateauPocket.height = 0.037500 m;
    plateauPocket.radius = 0.007500 m;
    plateauPocket.thickness = 0.001500 m;
    module Geometry.Boolean.BooleanDifference cameraPlateau;
    cameraPlateau.target = plateauTray.solid;
    cameraPlateau.tool = plateauPocket.solid;

    // camera glass: one sheet over the pocket with a hole for each lens ring, the flash, the rear sensor and the mic
    // lenses in this order: 48 MP Fusion main, 48 MP Fusion Ultra Wide, 48 MP Fusion Telephoto (rings dia 16.20 at drawn centres)
    let List<Length> lensX = [0.057480 m, 0.057480 m, 0.039490 m];
    let List<Length> lensY = [0.135640 m, 0.116400 m, 0.126020 m];
    let Length flashX = 0.013820 m;                     // flash, mic and rear sensor sit in one column
    let Length flashY = 0.136190 m;
    let Length micY = 0.126020 m;
    let Length sensorY = 0.115850 m;
    module Smartphone.Parts.Made.Slab glassBlank;
    glassBlank.cx = cx;
    glassBlank.cy = 0.125760 m;
    glassBlank.z = -0.001880 m;
    glassBlank.width = bodyW - 0.00915 m;
    glassBlank.height = 0.037500 m;
    glassBlank.radius = 0.007500 m;
    glassBlank.thickness = 0.0005 m;
    glassBlank.material = inputs.glassMaterial;
    let List<Length> glassHoleX = [lensX[0], lensX[1], lensX[2], flashX, flashX, flashX];
    let List<Length> glassHoleY = [lensY[0], lensY[1], lensY[2], flashY, sensorY, micY];
    let List<Length> glassHoleRadius = [0.008100 m, 0.008100 m, 0.008100 m, 0.003400 m, 0.003330 m, 0.000530 m];
    let List<Solid> glassHoles = [];
    for each h in range(6) {
      module Smartphone.Parts.Made.Rod glassHole;
      glassHole.x1 = glassHoleX[h];
      glassHole.y1 = glassHoleY[h];
      glassHole.z1 = -0.002000 m;
      glassHole.x2 = glassHoleX[h];
      glassHole.y2 = glassHoleY[h];
      glassHole.z2 = -0.001300 m;
      glassHole.radius = glassHoleRadius[h];
      append glassHole.solid to glassHoles;
    }
    module Geometry.Boolean.BooleanDifference cameraGlassCut;
    cameraGlassCut.target = glassBlank.solid;
    cameraGlassCut.tool = glassHoles[0];
    cameraGlassCut.tools = steps.glassHoles;
    module Geometry.Operations.AssignMaterial cameraGlass;
    cameraGlass.solid = cameraGlassCut.solid;
    cameraGlass.material = inputs.glassMaterial;

    // rear cameras, each: lens ring, sapphire cover glass, lens barrel, image sensor, sensor-shift OIS module
    let List<Solid> rearCamera = [];
    append cameraPlateau.solid to rearCamera;
    append cameraGlass.solid to rearCamera;
    for each c in range(3) {
      module Geometry.Solids.HollowTube lensRing;
      lensRing.x1 = lensX[c];
      lensRing.y1 = lensY[c];
      lensRing.z1 = -0.002100 m;
      lensRing.x2 = lensX[c];
      lensRing.y2 = lensY[c];
      lensRing.z2 = -0.001380 m;
      lensRing.radius = 0.008100 m;
      lensRing.wall = 0.000900 m;
      lensRing.material = inputs.bodyMaterial;
      module Smartphone.Parts.Made.Rod lensCover;
      lensCover.x1 = lensX[c];
      lensCover.y1 = lensY[c];
      lensCover.z1 = -0.001950 m;
      lensCover.x2 = lensX[c];
      lensCover.y2 = lensY[c];
      lensCover.z2 = -0.001650 m;
      lensCover.radius = 0.007000 m;
      lensCover.material = sapphire;
      module Smartphone.Parts.Made.Rod lensBarrel;
      lensBarrel.x1 = lensX[c];
      lensBarrel.y1 = lensY[c];
      lensBarrel.z1 = -0.001650 m;
      lensBarrel.x2 = lensX[c];
      lensBarrel.y2 = lensY[c];
      lensBarrel.z2 = 0.000900 m;
      lensBarrel.radius = 0.006100 m;
      lensBarrel.material = sapphire;
      module Smartphone.Parts.Made.Block imageSensor;
      imageSensor.x = lensX[c] - 0.007 m;
      imageSensor.y = lensY[c] - 0.007 m;
      imageSensor.z = 0.000900 m;
      imageSensor.sx = 0.014000 m;
      imageSensor.sy = 0.014000 m;
      imageSensor.sz = 0.001100 m;
      imageSensor.material = epoxy;
      module Smartphone.Parts.Made.Block stabiliser;
      stabiliser.x = lensX[c] - 0.008 m;
      stabiliser.y = lensY[c] - 0.008 m;
      stabiliser.z = 0.002000 m;
      stabiliser.sx = 0.016000 m;
      stabiliser.sy = 0.016000 m;
      stabiliser.sz = 0.003200 m;
      stabiliser.material = epoxy;
      append lensRing.solid to rearCamera;
      append lensCover.solid to rearCamera;
      append lensBarrel.solid to rearCamera;
      append imageSensor.solid to rearCamera;
      append stabiliser.solid to rearCamera;
    }
    // Telephoto tetraprism (4x / 8x)
    module Smartphone.Parts.Made.Block tetraprism;
    tetraprism.x = lensX[2] - 0.024 m;
    tetraprism.y = lensY[2] - 0.005 m;
    tetraprism.z = 0.002600 m;
    tetraprism.sx = 0.024000 m;
    tetraprism.sy = 0.010000 m;
    tetraprism.sz = 0.002600 m;
    tetraprism.material = "Glass";
    // True Tone flash ring (dia 6.80) and LED
    module Geometry.Solids.HollowTube flashRing;
    flashRing.x1 = flashX;
    flashRing.y1 = flashY;
    flashRing.z1 = -0.002100 m;
    flashRing.x2 = flashX;
    flashRing.y2 = flashY;
    flashRing.z2 = -0.001380 m;
    flashRing.radius = 0.003400 m;
    flashRing.wall = 0.000500 m;
    flashRing.material = inputs.bodyMaterial;
    module Smartphone.Parts.Made.Rod flashLED;
    flashLED.x1 = flashX;
    flashLED.y1 = flashY;
    flashLED.z1 = -0.001900 m;
    flashLED.x2 = flashX;
    flashLED.y2 = flashY;
    flashLED.z2 = -0.001380 m;
    flashLED.radius = 0.002900 m;
    flashLED.material = "Glass #f6ecd0";
    // Rear sensor ring (dia 6.65) and LiDAR scanner window
    module Geometry.Solids.HollowTube sensorRing;
    sensorRing.x1 = flashX;
    sensorRing.y1 = sensorY;
    sensorRing.z1 = -0.002100 m;
    sensorRing.x2 = flashX;
    sensorRing.y2 = sensorY;
    sensorRing.z2 = -0.001380 m;
    sensorRing.radius = 0.003330 m;
    sensorRing.wall = 0.000500 m;
    sensorRing.material = inputs.bodyMaterial;
    module Smartphone.Parts.Made.Rod lidarWindow;
    lidarWindow.x1 = flashX;
    lidarWindow.y1 = sensorY;
    lidarWindow.z1 = -0.001900 m;
    lidarWindow.x2 = flashX;
    lidarWindow.y2 = sensorY;
    lidarWindow.z2 = -0.001380 m;
    lidarWindow.radius = 0.002700 m;
    lidarWindow.material = "Glass #0b0c0e";
    // Rear microphone (dia 1.05)
    module Smartphone.Parts.Made.Rod rearMic;
    rearMic.x1 = flashX;
    rearMic.y1 = micY;
    rearMic.z1 = -0.001900 m;
    rearMic.x2 = flashX;
    rearMic.y2 = micY;
    rearMic.z2 = -0.001380 m;
    rearMic.radius = 0.000400 m;
    rearMic.material = "Glass #0b0c0e";
    // Camera flex cable bundle
    module Smartphone.Parts.Made.Block cameraFlex;
    cameraFlex.x = 0.008000 m;
    cameraFlex.y = 0.103000 m;
    cameraFlex.z = 0.000900 m;
    cameraFlex.sx = 0.040000 m;
    cameraFlex.sy = 0.005000 m;
    cameraFlex.sz = 0.000200 m;
    cameraFlex.material = kapton;
    append tetraprism.solid to rearCamera;
    append flashRing.solid to rearCamera;
    append flashLED.solid to rearCamera;
    append sensorRing.solid to rearCamera;
    append lidarWindow.solid to rearCamera;
    append rearMic.solid to rearCamera;
    append cameraFlex.solid to rearCamera;

    // ---- display: Ceramic Shield 2 cover glass to a 1.0 mm aluminium rim (estimate), 0.65 mm here plus a 0.05 mm printed top skin,
    // then the LTPO OLED stack below it (6.3 in, 2622x1206, active area 66.57 x 144.73); depths measured down from the front face
    module Smartphone.Parts.Made.Slab coverGlass;
    coverGlass.cx = cx;
    coverGlass.cy = cy;
    coverGlass.z = bodyT - 0.0007 m;
    coverGlass.width = bodyW - 0.002 m;
    coverGlass.height = bodyH - 0.002 m;
    coverGlass.radius = inputs.cornerRadius - 0.001000 m;
    coverGlass.thickness = 0.000650 m;
    coverGlass.material = blackGlass;
    // The visible face of the screen (lit wallpaper, black border, Dynamic Island) is its own class, so hovering it highlights the whole screen
    module Smartphone.Parts.Made.ScreenFace screenFace;
    screenFace.cornerRadius = inputs.cornerRadius;
    screenFace.bodyWidth = bodyW;
    screenFace.bodyHeight = bodyH;
    screenFace.bodyThickness = bodyT;
    module Smartphone.Parts.Made.Slab oledPanel;
    oledPanel.cx = cx;
    oledPanel.cy = cy;
    oledPanel.z = bodyT - 0.0011 m;
    oledPanel.width = bodyW - 0.00528 m;
    oledPanel.height = bodyH - 0.00528 m;
    oledPanel.radius = inputs.cornerRadius - 0.002640 m;
    oledPanel.thickness = 0.000300 m;
    oledPanel.material = blackGlass;
    // Polarizer / anti-reflective film
    module Smartphone.Parts.Made.Slab polarizer;
    polarizer.cx = cx;
    polarizer.cy = cy;
    polarizer.z = bodyT - 0.0008 m;
    polarizer.width = bodyW - 0.00528 m;
    polarizer.height = bodyH - 0.00528 m;
    polarizer.radius = inputs.cornerRadius - 0.002640 m;
    polarizer.thickness = 0.000100 m;
    polarizer.material = blackGlass;
    // OLED copper / polyimide backing film
    module Smartphone.Parts.Made.Slab oledBacking;
    oledBacking.cx = cx;
    oledBacking.cy = cy;
    oledBacking.z = bodyT - 0.0013 m;
    oledBacking.width = bodyW - 0.00585 m;
    oledBacking.height = bodyH - 0.00601 m;
    oledBacking.radius = inputs.cornerRadius - 0.003000 m;
    oledBacking.thickness = 0.000200 m;
    oledBacking.material = "Copper";
    // Display flex (folded under panel) and driver IC
    module Smartphone.Parts.Made.Block displayFlex;
    displayFlex.x = 0.024000 m;
    displayFlex.y = 0.003500 m;
    displayFlex.z = bodyT - 0.00155 m;
    displayFlex.sx = 0.024000 m;
    displayFlex.sy = 0.010000 m;
    displayFlex.sz = 0.000200 m;
    displayFlex.material = kapton;
    module Smartphone.Parts.Made.Block displayDriver;
    displayDriver.x = 0.028000 m;
    displayDriver.y = 0.010500 m;
    displayDriver.z = bodyT - 0.00155 m;
    displayDriver.sx = 0.016000 m;
    displayDriver.sy = 0.003500 m;
    displayDriver.sz = 0.000250 m;
    displayDriver.material = epoxy;
    // Display perimeter adhesive gasket
    module Smartphone.Parts.Made.Slab perimeterAdhesive;
    perimeterAdhesive.cx = cx;
    perimeterAdhesive.cy = cy;
    perimeterAdhesive.z = bodyT - 0.00135 m;
    perimeterAdhesive.width = bodyW - 0.004 m;
    perimeterAdhesive.height = bodyH - 0.004 m;
    perimeterAdhesive.radius = inputs.cornerRadius - 0.002000 m;
    perimeterAdhesive.thickness = 0.000250 m;
    perimeterAdhesive.material = "Foam";
    let List<Solid> display = [coverGlass.solid, oledPanel.solid, polarizer.solid, oledBacking.solid, displayFlex.solid, displayDriver.solid, perimeterAdhesive.solid];

    // ---- front sensors under the Dynamic Island: TrueDepth module (pill 19.74 x 5.12, Apple front-camera keepout) and its four
    // lenses in a row: 18 MP Center Stage camera, infrared camera, dot projector, flood illuminator
    module Smartphone.Parts.Made.Slab trueDepthModule;
    trueDepthModule.cx = cx;
    trueDepthModule.cy = islandY;
    trueDepthModule.z = bodyT - 0.00185 m;
    trueDepthModule.width = 0.019740 m;
    trueDepthModule.height = 0.005120 m;
    trueDepthModule.radius = 0.002550 m;
    trueDepthModule.thickness = 0.000600 m;
    trueDepthModule.material = epoxy;
    let List<Solid> front = [trueDepthModule.solid];
    let List<Length> frontLensOffset = [0.0052 m, -0.0006 m, -0.0055 m, 0.0087 m];
    let List<Length> frontLensRadius = [0.001700 m, 0.001300 m, 0.001300 m, 0.000900 m];
    for each f in range(4) {
      module Smartphone.Parts.Made.Rod frontLens;
      frontLens.x1 = cx + frontLensOffset[f];
      frontLens.y1 = islandY;
      frontLens.z1 = bodyT - 0.00215 m;
      frontLens.x2 = cx + frontLensOffset[f];
      frontLens.y2 = islandY;
      frontLens.z2 = bodyT - 0.0011 m;
      frontLens.radius = frontLensRadius[f];
      frontLens.material = sapphire;
      append frontLens.solid to front;
    }
    // Front proximity / ambient-light sensor (5.55 x 1.40 at 10.85 below top)
    module Smartphone.Parts.Made.Block proximitySensor;
    proximitySensor.x = 0.019080 m;
    proximitySensor.y = bodyH - 0.01155 m;
    proximitySensor.z = bodyT - 0.00215 m;
    proximitySensor.sx = 0.005550 m;
    proximitySensor.sy = 0.001400 m;
    proximitySensor.sz = 0.001050 m;
    proximitySensor.material = sapphire;
    // Earpiece speaker and its acoustic mesh
    module Smartphone.Parts.Made.Block earSpeaker;
    earSpeaker.x = cx - 0.007 m;
    earSpeaker.y = bodyH - 0.0036 m;
    earSpeaker.z = bodyT - 0.00275 m;
    earSpeaker.sx = 0.014000 m;
    earSpeaker.sy = 0.002200 m;
    earSpeaker.sz = 0.001400 m;
    earSpeaker.material = steel304;
    module Smartphone.Parts.Made.Block earMesh;
    earMesh.x = cx - 0.006 m;
    earMesh.y = bodyH - 0.003 m;
    earMesh.z = bodyT - 0.00145 m;
    earMesh.sx = 0.012000 m;
    earMesh.sy = 0.000800 m;
    earMesh.sz = 0.000150 m;
    earMesh.material = meshSteel;
    append proximitySensor.solid to front;
    append earSpeaker.solid to front;
    append earMesh.solid to front;

    // ---- back: Ceramic Shield back glass (inset, wireless charging area), its adhesive gasket, and the two structural ribs
    module Smartphone.Parts.Made.Slab backGlassPanel;
    backGlassPanel.cx = cx;
    backGlassPanel.cy = 0.051955 m;
    backGlassPanel.z = 0 m;
    backGlassPanel.width = bodyW - 0.00795 m;
    backGlassPanel.height = 0.098110 m;
    backGlassPanel.radius = inputs.cornerRadius - 0.003500 m;
    backGlassPanel.thickness = 0.000800 m;
    backGlassPanel.material = inputs.glassMaterial;
    module Smartphone.Parts.Made.Slab backGasket;
    backGasket.cx = cx;
    backGasket.cy = 0.051955 m;
    backGasket.z = 0.000800 m;
    backGasket.width = bodyW - 0.00995 m;
    backGasket.height = 0.096110 m;
    backGasket.radius = inputs.cornerRadius - 0.004500 m;
    backGasket.thickness = 0.000150 m;
    backGasket.material = "Foam";
    let List<Solid> ribs = [];
    for each ribY in [0.099 m, 0.0195 m] {                 // above and below the battery
      module Smartphone.Parts.Made.Block rib;
      rib.x = 0.006000 m;
      rib.y = ribY;
      rib.z = 0.000900 m;
      rib.sx = bodyW - 0.012 m;
      rib.sy = 0.001400 m;
      rib.sz = 0.004200 m;
      rib.material = inputs.bodyMaterial;
      append rib.solid to ribs;
    }

    // ---- pear logo on the back glass: the pear, a shaded crescent and a highlight over it, then a two-tone leaf and the stem,
    // drawn in thin layers behind the glass (outlines generated from a smooth union of two bulbs). Points are [x from the
    // centre line, y from the bottom] in mm; each layer has its depth behind z = 0 and its colour.
    let List<List<Real>> logoPear = [
      [1.831, 44.054], [2.34, 44.168], [2.844, 44.318], [3.342, 44.505], [3.833, 44.73], [4.273, 44.969], [4.7, 45.239], [5.123, 45.549], [5.517, 45.88],
      [5.887, 46.238], [6.23, 46.617], [6.552, 47.026], [6.838, 47.443], [7.101, 47.891], [7.343, 48.375], [7.541, 48.853], [7.713, 49.367], [7.844, 49.874],
      [7.938, 50.376], [8.001, 50.913], [8.025, 51.444], [8.012, 51.969], [7.964, 52.489], [7.88, 53.003], [7.761, 53.511], [7.606, 54.014], [7.414, 54.51],
      [7.202, 54.964], [6.956, 55.411], [6.673, 55.853], [6.35, 56.289], [6.016, 56.682], [5.652, 57.06], [5.271, 57.414], [4.868, 57.757], [4.476, 58.08],
      [4.099, 58.416], [3.769, 58.8], [3.531, 59.249], [3.371, 59.751], [3.242, 60.24], [3.097, 60.721], [2.904, 61.218], [2.676, 61.668], [2.388, 62.11],
      [2.06, 62.504], [1.696, 62.852], [1.297, 63.153], [0.862, 63.409], [0.396, 63.614], [-0.115, 63.769], [-0.616, 63.856], [-1.147, 63.884], [-1.669, 63.847],
      [-2.18, 63.747], [-2.682, 63.584], [-3.172, 63.354], [-3.615, 63.076], [-4.005, 62.76], [-4.359, 62.397], [-4.69, 61.962], [-4.95, 61.518], [-5.158, 61.039],
      [-5.312, 60.525], [-5.401, 60.024], [-5.438, 59.491], [-5.423, 58.966], [-5.372, 58.447], [-5.313, 57.929], [-5.302, 57.404], [-5.396, 56.909], [-5.598, 56.424],
      [-5.835, 55.981], [-6.08, 55.537], [-6.322, 55.07], [-6.531, 54.613], [-6.718, 54.138], [-6.882, 53.625], [-7.007, 53.119], [-7.097, 52.618], [-7.152, 52.119],
      [-7.175, 51.591], [-7.161, 51.066], [-7.112, 50.547], [-7.027, 50.033], [-6.907, 49.525], [-6.752, 49.022], [-6.559, 48.526], [-6.346, 48.073], [-6.099, 47.625],
      [-5.814, 47.183], [-5.491, 46.752], [-5.148, 46.356], [-4.765, 45.971], [-4.381, 45.636], [-3.974, 45.325], [-3.527, 45.031], [-3.077, 44.778], [-2.586, 44.545],
      [-2.12, 44.362], [-1.641, 44.209], [-1.134, 44.085], [-0.634, 43.997], [-0.098, 43.941], [0.433, 43.923], [0.957, 43.941], [1.475, 43.996]];
    let List<List<Real>> logoShade = [
      [1.831, 44.054], [2.34, 44.168], [2.844, 44.318], [3.342, 44.505], [3.833, 44.73], [4.273, 44.969], [4.7, 45.239], [5.123, 45.549], [5.517, 45.88],
      [5.015, 45.776], [4.551, 45.575], [4.052, 45.398], [3.563, 45.262], [3.036, 45.153], [2.52, 45.084], [1.998, 45.05], [1.47, 45.052], [0.946, 45.091],
      [0.439, 45.163], [-0.065, 45.27], [-0.575, 45.416], [-1.047, 45.586], [-1.523, 45.795], [-1.969, 46.028], [-2.418, 46.302], [-2.829, 46.593], [-3.249, 46.936],
      [-3.623, 47.287], [-3.972, 47.663], [-4.303, 48.072], [-4.61, 48.51], [-4.877, 48.954], [-5.108, 49.404], [-5.32, 49.898], [-5.494, 50.398], [-5.631, 50.903],
      [-5.734, 51.414], [-5.8, 51.931], [-5.832, 52.453], [-5.827, 52.975], [-5.79, 53.474], [-5.719, 53.972], [-5.617, 54.461], [-5.47, 54.984], [-5.304, 55.457],
      [-5.103, 55.935], [-4.871, 56.412], [-4.629, 56.861], [-4.383, 57.306], [-4.154, 57.77], [-3.997, 58.259], [-3.956, 58.793], [-4, 59.313], [-4.06, 59.831],
      [-4.095, 60.353], [-4.086, 60.881], [-4.019, 61.419], [-3.897, 61.925], [-3.723, 62.399], [-3.498, 62.847], [-3.203, 63.292], [-3.651, 63.049], [-4.046, 62.722],
      [-4.393, 62.357], [-4.695, 61.955], [-4.95, 61.518], [-5.158, 61.039], [-5.312, 60.525], [-5.401, 60.024], [-5.438, 59.491], [-5.423, 58.966], [-5.372, 58.447],
      [-5.313, 57.929], [-5.302, 57.404], [-5.396, 56.909], [-5.598, 56.424], [-5.835, 55.981], [-6.08, 55.537], [-6.322, 55.07], [-6.531, 54.613], [-6.718, 54.138],
      [-6.882, 53.625], [-7.007, 53.119], [-7.097, 52.618], [-7.152, 52.119], [-7.175, 51.591], [-7.161, 51.066], [-7.112, 50.547], [-7.027, 50.033], [-6.907, 49.525],
      [-6.752, 49.022], [-6.559, 48.526], [-6.346, 48.073], [-6.099, 47.625], [-5.814, 47.183], [-5.491, 46.752], [-5.148, 46.356], [-4.765, 45.971], [-4.381, 45.636],
      [-3.974, 45.325], [-3.527, 45.031], [-3.077, 44.778], [-2.586, 44.545], [-2.12, 44.362], [-1.641, 44.209], [-1.134, 44.085], [-0.634, 43.997], [-0.098, 43.941],
      [0.433, 43.923], [0.957, 43.941], [1.475, 43.996]];
    let List<List<Real>> logoHighlight = [
      [3.688, 52.049], [4.084, 52.366], [4.317, 52.844], [4.435, 53.349], [4.478, 53.883], [4.46, 54.408], [4.39, 54.924], [4.27, 55.432], [4.094, 55.931],
      [3.869, 56.382], [3.544, 56.818], [3.129, 57.114], [2.603, 57.106], [2.216, 56.729], [2.013, 56.251], [1.912, 55.748], [1.879, 55.216], [1.906, 54.692],
      [1.984, 54.178], [2.112, 53.671], [2.291, 53.189], [2.523, 52.745], [2.852, 52.328], [3.282, 52.05]];
    let List<List<Real>> logoLeafLight = [
      [-2.394, 64.846], [-1.866, 64.752], [-1.384, 64.718], [-0.929, 64.72], [-0.5, 64.756], [-0.098, 64.829], [0.274, 64.941], [0.616, 65.093], [0.927, 65.287],
      [1.208, 65.521], [1.458, 65.794], [1.68, 66.105], [1.877, 66.451], [2.051, 66.826], [2.205, 67.228], [2.342, 67.652], [2.464, 68.096], [2.558, 68.577],
      [2.327, 68.277], [2.095, 67.98], [1.858, 67.687], [1.616, 67.403], [1.366, 67.129], [1.107, 66.867], [0.837, 66.618], [0.557, 66.384], [0.266, 66.164],
      [-0.036, 65.96], [-0.35, 65.77], [-0.673, 65.593], [-1.006, 65.428], [-1.346, 65.273], [-1.692, 65.126], [-2.042, 64.985]];
    let List<List<Real>> logoLeafDark = [
      [-2.042, 64.985], [-1.692, 65.126], [-1.346, 65.273], [-1.006, 65.428], [-0.673, 65.593], [-0.35, 65.77], [-0.036, 65.96], [0.266, 66.164], [0.557, 66.384],
      [0.837, 66.618], [1.107, 66.867], [1.366, 67.129], [1.616, 67.403], [1.858, 67.687], [2.095, 67.98], [2.327, 68.277], [2.558, 68.577], [2.191, 68.458],
      [1.848, 68.307], [1.512, 68.147], [1.181, 67.98], [0.854, 67.808], [0.533, 67.629], [0.217, 67.442], [-0.093, 67.247], [-0.395, 67.042], [-0.689, 66.826],
      [-0.974, 66.598], [-1.249, 66.356], [-1.512, 66.1], [-1.762, 65.826], [-1.999, 65.534], [-2.217, 65.218], [-2.394, 64.846]];
    let List<List<Real>> logoStem = [
      [-1.422, 63.559], [-1.551, 64.013], [-1.725, 64.467], [-1.926, 64.91], [-2.151, 65.344], [-2.397, 65.772], [-2.662, 66.195], [-2.943, 66.611], [-3.281, 66.397],
      [-3.03, 65.971], [-2.801, 65.547], [-2.592, 65.121], [-2.406, 64.695], [-2.246, 64.269], [-2.116, 63.846], [-2.023, 63.409]];
    let List<List<List<Real>>> logoOutlines = [logoPear, logoShade, logoHighlight, logoLeafLight, logoLeafDark, logoStem];
    let List<Length> logoZ = [-0.000050 m, -0.000100 m, -0.000100 m, -0.000150 m, -0.000150 m, -0.000200 m];
    let List<String> logoColour = ["Glass #b8c93c", "Glass #8c9f2a", "Glass #e3ec97", "Glass #5c9a3f", "Glass #3f7330", "Glass #5a4322"];
    let List<Solid> logo = [];
    for each layer in range(6) {
      let List<Point> outline = [];
      for each xy in logoOutlines[layer] {
        module Geometry.Points.PointXYZ corner;
        corner.x = cx + xy[0] * 0.001 m;
        corner.y = xy[1] * 0.001 m;
        corner.z = logoZ[layer];
        append corner.point to outline;
      }
      module Geometry.Profiles.ClosedPolygonProfile logoProfile;
      logoProfile.points = outline;
      module Geometry.Points.PointXYZ logoOrigin;
      logoOrigin.x = cx;
      logoOrigin.y = 0.053423 m;
      logoOrigin.z = logoZ[layer];
      module Geometry.Planes.PlaneThroughPointNormal logoPlane;
      logoPlane.point = logoOrigin.point;
      logoPlane.nx = 0;
      logoPlane.ny = 0;
      logoPlane.nz = 1;
      module Geometry.Solids.ExtrudeClosedProfile logoSolid;
      logoSolid.profile = logoProfile.profile;
      logoSolid.plane = logoPlane.plane;
      logoSolid.distance = 0.00005 m;
      module Geometry.Operations.AssignMaterial logoLayer;
      logoLayer.solid = logoSolid.solid;
      logoLayer.material = logoColour[layer];
      append logoLayer.solid to logo;
    }

    // ---- side-button parts: SIM ejector pinhole, Camera Control force sensor, side button flex cable
    module Smartphone.Parts.Made.Rod simPinhole;
    simPinhole.x1 = -0.000050 m;
    simPinhole.y1 = 0.041270 m;
    simPinhole.z1 = cz;
    simPinhole.x2 = 0.000030 m;
    simPinhole.y2 = 0.041270 m;
    simPinhole.z2 = cz;
    simPinhole.radius = 0.000450 m;
    simPinhole.material = "Glass #0b0c0e";
    module Smartphone.Parts.Made.Block cameraControlSensor;
    cameraControlSensor.x = bodyW - 0.0036 m;
    cameraControlSensor.y = 0.045610 m;
    cameraControlSensor.z = 0.003000 m;
    cameraControlSensor.sx = 0.002200 m;
    cameraControlSensor.sy = 0.012000 m;
    cameraControlSensor.sz = 0.002600 m;
    cameraControlSensor.material = epoxy;
    module Smartphone.Parts.Made.Block buttonFlex;
    buttonFlex.x = 0.002000 m;
    buttonFlex.y = 0.084010 m;
    buttonFlex.z = 0.003800 m;
    buttonFlex.sx = 0.003000 m;
    buttonFlex.sy = 0.034000 m;
    buttonFlex.sz = 0.000150 m;
    buttonFlex.material = kapton;
    append simPinhole.solid to buttons;
    append cameraControlSensor.solid to buttons;
    append buttonFlex.solid to buttons;

    // ---- USB-C receptacle: stainless shell (outer pill less inner pill), contact tongue, flex cable
    module Smartphone.Parts.Made.PillY usbcShellOuter;
    usbcShellOuter.cx = cx;
    usbcShellOuter.start = 0.000800 m;
    usbcShellOuter.cz = cz;
    usbcShellOuter.length = 0.008400 m;
    usbcShellOuter.height = 0.002600 m;
    usbcShellOuter.depth = 0.006200 m;
    usbcShellOuter.material = "Stainless Steel";
    module Smartphone.Parts.Made.PillY usbcShellInner;
    usbcShellInner.cx = cx;
    usbcShellInner.start = 0.000700 m;
    usbcShellInner.cz = cz;
    usbcShellInner.length = 0.007800 m;
    usbcShellInner.height = 0.002040 m;
    usbcShellInner.depth = 0.006600 m;
    module Geometry.Boolean.BooleanDifference usbcShell;
    usbcShell.target = usbcShellOuter.solid;
    usbcShell.tool = usbcShellInner.solid;
    module Smartphone.Parts.Made.Block usbcTongue;
    usbcTongue.x = cx - 0.0034 m;
    usbcTongue.y = 0.002000 m;
    usbcTongue.z = cz - 0.0004 m;
    usbcTongue.sx = 0.006800 m;
    usbcTongue.sy = 0.005000 m;
    usbcTongue.sz = 0.000800 m;
    usbcTongue.material = "Nylon";
    module Smartphone.Parts.Made.Block usbcFlex;
    usbcFlex.x = cx - 0.008 m;
    usbcFlex.y = 0.007500 m;
    usbcFlex.z = 0.004400 m;
    usbcFlex.sx = 0.016000 m;
    usbcFlex.sy = 0.004000 m;
    usbcFlex.sz = 0.000150 m;
    usbcFlex.material = kapton;
    let List<Solid> ports = [usbcShell.solid, usbcTongue.solid, usbcFlex.solid];

    // ---- fasteners: the two bottom pentalobe screws (dia 1.50) in their wells, then eight internal board / bracket screws
    let List<Solid> fasteners = [];
    for each side in [-1, 1] {
      module Smartphone.Parts.Made.Rod pentalobeScrew;
      pentalobeScrew.x1 = cx + side * screwOffset;
      pentalobeScrew.y1 = 0.000500 m;
      pentalobeScrew.z1 = cz;
      pentalobeScrew.x2 = cx + side * screwOffset;
      pentalobeScrew.y2 = 0.001200 m;
      pentalobeScrew.z2 = cz;
      pentalobeScrew.radius = 0.000650 m;
      pentalobeScrew.material = "Steel";
      append pentalobeScrew.solid to fasteners;
    }
    let List<Length> screwX = [0.009 m, 0.063 m, 0.009 m, 0.063 m, 0.010 m, 0.061 m, cx, cx];
    let List<Length> screwY = [0.100 m, 0.100 m, 0.146 m, 0.146 m, 0.020 m, 0.020 m, 0.100 m, 0.020 m];
    let List<Length> screwZ = [0.0054 m, 0.0054 m, 0.0054 m, 0.0054 m, 0.0054 m, 0.0054 m, 0.0054 m, 0.0047 m];
    for each s in range(8) {
      module Smartphone.Parts.Made.Rod boardScrew;
      boardScrew.x1 = screwX[s];
      boardScrew.y1 = screwY[s];
      boardScrew.z1 = screwZ[s];
      boardScrew.x2 = screwX[s];
      boardScrew.y2 = screwY[s];
      boardScrew.z2 = screwZ[s] + 0.0012 m;
      boardScrew.radius = 0.001000 m;
      boardScrew.material = "Steel";
      append boardScrew.solid to fasteners;
    }

    // ---- bottom speaker / port grille meshes behind the port holes (left and right of the USB-C)
    module Smartphone.Parts.Made.Block speakerMeshLeft;
    speakerMeshLeft.x = cx - 0.021525 m;
    speakerMeshLeft.y = 0.001350 m;
    speakerMeshLeft.z = cz - 0.0012 m;
    speakerMeshLeft.sx = 0.011000 m;
    speakerMeshLeft.sy = 0.000300 m;
    speakerMeshLeft.sz = 0.002400 m;
    speakerMeshLeft.material = meshSteel;
    module Smartphone.Parts.Made.Block speakerMeshRight;
    speakerMeshRight.x = cx + 0.010475 m;
    speakerMeshRight.y = 0.001350 m;
    speakerMeshRight.z = cz - 0.0012 m;
    speakerMeshRight.sx = 0.011000 m;
    speakerMeshRight.sy = 0.000300 m;
    speakerMeshRight.sz = 0.002400 m;
    speakerMeshRight.material = meshSteel;

    // ---- battery: stacked lithium-ion cell, steel shield plate, two stretch-release adhesive strips, protection flex, connector
    module Smartphone.Parts.Made.Block batteryCell;
    batteryCell.x = 0.008000 m;
    batteryCell.y = 0.022000 m;
    batteryCell.z = 0.002300 m;
    batteryCell.sx = 0.056000 m;
    batteryCell.sy = 0.076000 m;
    batteryCell.sz = 0.003800 m;
    batteryCell.material = "Lithium-ion Cell #a3a8ae";
    module Smartphone.Parts.Made.Block batteryShield;
    batteryShield.x = 0.007500 m;
    batteryShield.y = 0.021500 m;
    batteryShield.z = 0.006100 m;
    batteryShield.sx = 0.057000 m;
    batteryShield.sy = 0.077000 m;
    batteryShield.sz = 0.000300 m;
    batteryShield.material = steel304;
    module Smartphone.Parts.Made.Block batteryTabLeft;
    batteryTabLeft.x = 0.008000 m;
    batteryTabLeft.y = 0.022000 m;
    batteryTabLeft.z = 0.002200 m;
    batteryTabLeft.sx = 0.001200 m;
    batteryTabLeft.sy = 0.076000 m;
    batteryTabLeft.sz = 0.000100 m;
    batteryTabLeft.material = "Foam";
    module Smartphone.Parts.Made.Block batteryTabRight;
    batteryTabRight.x = 0.062800 m;
    batteryTabRight.y = 0.022000 m;
    batteryTabRight.z = 0.002200 m;
    batteryTabRight.sx = 0.001200 m;
    batteryTabRight.sy = 0.076000 m;
    batteryTabRight.sz = 0.000100 m;
    batteryTabRight.material = "Foam";
    module Smartphone.Parts.Made.Block batteryFlex;
    batteryFlex.x = 0.030000 m;
    batteryFlex.y = 0.097500 m;
    batteryFlex.z = 0.002600 m;
    batteryFlex.sx = 0.016000 m;
    batteryFlex.sy = 0.003000 m;
    batteryFlex.sz = 0.000200 m;
    batteryFlex.material = kapton;
    module Smartphone.Parts.Made.Block batteryConnector;
    batteryConnector.x = 0.035000 m;
    batteryConnector.y = 0.099500 m;
    batteryConnector.z = 0.005400 m;
    batteryConnector.sx = 0.006000 m;
    batteryConnector.sy = 0.002500 m;
    batteryConnector.sz = 0.000700 m;
    batteryConnector.material = "Brass";
    let List<Solid> battery = [batteryCell.solid, batteryShield.solid, batteryTabLeft.solid, batteryTabRight.solid, batteryFlex.solid, batteryConnector.solid];

    // ---- logic: main logic board (dual-layer stack, inset 8 mm each side) and lower USB-C board, then the chips on it
    module Smartphone.Parts.Made.Block logicBoard;
    logicBoard.x = 0.008000 m;
    logicBoard.y = 0.101000 m;
    logicBoard.z = 0.005400 m;
    logicBoard.sx = bodyW - 0.016 m;
    logicBoard.sy = 0.044500 m;
    logicBoard.sz = 0.000800 m;
    logicBoard.material = "FR4 Laminate #24402f";
    module Smartphone.Parts.Made.Block lowerBoard;
    lowerBoard.x = 0.009000 m;
    lowerBoard.y = 0.003000 m;
    lowerBoard.z = 0.005000 m;
    lowerBoard.sx = bodyW - 0.018 m;
    lowerBoard.sy = 0.009000 m;
    lowerBoard.sz = 0.000700 m;
    lowerBoard.material = "FR4 Laminate #24402f";
    // A20 Pro system-on-chip with 12 GB LPDDR5X memory stacked on it (package-on-package)
    module Smartphone.Parts.Made.Block socChip;
    socChip.x = 0.010000 m;
    socChip.y = 0.122000 m;
    socChip.z = 0.006200 m;
    socChip.sx = 0.013000 m;
    socChip.sy = 0.013000 m;
    socChip.sz = 0.000600 m;
    socChip.material = epoxy;
    module Smartphone.Parts.Made.Block ramChip;
    ramChip.x = 0.010000 m;
    ramChip.y = 0.122000 m;
    ramChip.z = 0.006800 m;
    ramChip.sx = 0.013000 m;
    ramChip.sy = 0.013000 m;
    ramChip.sz = 0.000400 m;
    ramChip.material = epoxy;
    // NAND flash storage
    module Smartphone.Parts.Made.Block nandChip;
    nandChip.x = 0.026000 m;
    nandChip.y = 0.127000 m;
    nandChip.z = 0.006200 m;
    nandChip.sx = 0.011000 m;
    nandChip.sy = 0.013000 m;
    nandChip.sz = 0.000600 m;
    nandChip.material = epoxy;
    // Power management IC
    module Smartphone.Parts.Made.Block pmic;
    pmic.x = 0.040000 m;
    pmic.y = 0.127000 m;
    pmic.z = 0.006200 m;
    pmic.sx = 0.008000 m;
    pmic.sy = 0.008000 m;
    pmic.sz = 0.000500 m;
    pmic.material = epoxy;
    // Audio codec
    module Smartphone.Parts.Made.Block audioCodec;
    audioCodec.x = 0.040000 m;
    audioCodec.y = 0.117000 m;
    audioCodec.z = 0.006200 m;
    audioCodec.sx = 0.006000 m;
    audioCodec.sy = 0.006000 m;
    audioCodec.sz = 0.000500 m;
    audioCodec.material = epoxy;
    // Charger IC
    module Smartphone.Parts.Made.Block chargerIC;
    chargerIC.x = 0.050000 m;
    chargerIC.y = 0.117000 m;
    chargerIC.z = 0.006200 m;
    chargerIC.sx = 0.007000 m;
    chargerIC.sy = 0.007000 m;
    chargerIC.sz = 0.000500 m;
    chargerIC.material = epoxy;
    // Battery fuel gauge
    module Smartphone.Parts.Made.Block batteryGauge;
    batteryGauge.x = 0.050000 m;
    batteryGauge.y = 0.127000 m;
    batteryGauge.z = 0.006200 m;
    batteryGauge.sx = 0.005000 m;
    batteryGauge.sy = 0.005000 m;
    batteryGauge.sz = 0.000400 m;
    batteryGauge.material = epoxy;
    // Secure Element
    module Smartphone.Parts.Made.Block secureElement;
    secureElement.x = 0.026000 m;
    secureElement.y = 0.118000 m;
    secureElement.z = 0.006200 m;
    secureElement.sx = 0.006000 m;
    secureElement.sy = 0.006000 m;
    secureElement.sz = 0.000400 m;
    secureElement.material = epoxy;
    // C2 modem
    module Smartphone.Parts.Made.Block modemC2;
    modemC2.x = 0.026000 m;
    modemC2.y = 0.104000 m;
    modemC2.z = 0.006200 m;
    modemC2.sx = 0.012000 m;
    modemC2.sy = 0.012000 m;
    modemC2.sz = 0.000500 m;
    modemC2.material = epoxy;
    // RF transceiver
    module Smartphone.Parts.Made.Block rfTransceiver;
    rfTransceiver.x = 0.041000 m;
    rfTransceiver.y = 0.104000 m;
    rfTransceiver.z = 0.006200 m;
    rfTransceiver.sx = 0.008000 m;
    rfTransceiver.sy = 0.008000 m;
    rfTransceiver.sz = 0.000400 m;
    rfTransceiver.material = epoxy;
    // N1 Wi-Fi / Bluetooth chip
    module Smartphone.Parts.Made.Block wifiN1;
    wifiN1.x = 0.052000 m;
    wifiN1.y = 0.104000 m;
    wifiN1.z = 0.006200 m;
    wifiN1.sx = 0.010000 m;
    wifiN1.sy = 0.010000 m;
    wifiN1.sz = 0.000400 m;
    wifiN1.material = epoxy;
    // Ultra Wideband chip
    module Smartphone.Parts.Made.Block uwbChip;
    uwbChip.x = 0.054000 m;
    uwbChip.y = 0.136000 m;
    uwbChip.z = 0.006200 m;
    uwbChip.sx = 0.006000 m;
    uwbChip.sy = 0.006000 m;
    uwbChip.sz = 0.000400 m;
    uwbChip.material = epoxy;
    // NFC controller
    module Smartphone.Parts.Made.Block nfcController;
    nfcController.x = 0.041000 m;
    nfcController.y = 0.138000 m;
    nfcController.z = 0.006200 m;
    nfcController.sx = 0.006000 m;
    nfcController.sy = 0.006000 m;
    nfcController.sz = 0.000400 m;
    nfcController.material = epoxy;
    // GNSS receiver
    module Smartphone.Parts.Made.Block gnssChip;
    gnssChip.x = 0.028000 m;
    gnssChip.y = 0.141000 m;
    gnssChip.z = 0.006200 m;
    gnssChip.sx = 0.006000 m;
    gnssChip.sy = 0.006000 m;
    gnssChip.sz = 0.000400 m;
    gnssChip.material = epoxy;
    // Power amplifiers (high band, mid band)
    module Smartphone.Parts.Made.Block powerAmpHigh;
    powerAmpHigh.x = 0.009000 m;
    powerAmpHigh.y = 0.106000 m;
    powerAmpHigh.z = 0.006200 m;
    powerAmpHigh.sx = 0.008000 m;
    powerAmpHigh.sy = 0.006000 m;
    powerAmpHigh.sz = 0.000500 m;
    powerAmpHigh.material = epoxy;
    module Smartphone.Parts.Made.Block powerAmpMid;
    powerAmpMid.x = 0.009000 m;
    powerAmpMid.y = 0.138000 m;
    powerAmpMid.z = 0.006200 m;
    powerAmpMid.sx = 0.008000 m;
    powerAmpMid.sy = 0.006000 m;
    powerAmpMid.sz = 0.000500 m;
    powerAmpMid.material = epoxy;
    // Shield cans over the SoC and the RF section, thermal pad on the SoC
    module Smartphone.Parts.Made.Block shieldCanSoC;
    shieldCanSoC.x = 0.008500 m;
    shieldCanSoC.y = 0.120500 m;
    shieldCanSoC.z = 0.007250 m;
    shieldCanSoC.sx = 0.016000 m;
    shieldCanSoC.sy = 0.016000 m;
    shieldCanSoC.sz = 0.000250 m;
    shieldCanSoC.material = steel304;
    module Smartphone.Parts.Made.Block shieldCanRF;
    shieldCanRF.x = 0.024000 m;
    shieldCanRF.y = 0.102500 m;
    shieldCanRF.z = 0.006750 m;
    shieldCanRF.sx = 0.034000 m;
    shieldCanRF.sy = 0.014000 m;
    shieldCanRF.sz = 0.000250 m;
    shieldCanRF.material = steel304;
    module Smartphone.Parts.Made.Block thermalPad;
    thermalPad.x = 0.009500 m;
    thermalPad.y = 0.121500 m;
    thermalPad.z = 0.007100 m;
    thermalPad.sx = 0.015000 m;
    thermalPad.sy = 0.015000 m;
    thermalPad.sz = 0.000100 m;
    thermalPad.material = "Foam";
    // Board-to-board connectors: display, camera, antenna, lower board
    module Smartphone.Parts.Made.Block connectorDisplay;
    connectorDisplay.x = 0.022000 m;
    connectorDisplay.y = 0.101800 m;
    connectorDisplay.z = 0.005900 m;
    connectorDisplay.sx = 0.004000 m;
    connectorDisplay.sy = 0.006000 m;
    connectorDisplay.sz = 0.000600 m;
    connectorDisplay.material = "Brass";
    module Smartphone.Parts.Made.Block connectorCamera;
    connectorCamera.x = 0.010000 m;
    connectorCamera.y = 0.101800 m;
    connectorCamera.z = 0.005900 m;
    connectorCamera.sx = 0.004000 m;
    connectorCamera.sy = 0.006000 m;
    connectorCamera.sz = 0.000600 m;
    connectorCamera.material = "Brass";
    module Smartphone.Parts.Made.Block connectorAntenna;
    connectorAntenna.x = 0.056000 m;
    connectorAntenna.y = 0.101800 m;
    connectorAntenna.z = 0.005900 m;
    connectorAntenna.sx = 0.004000 m;
    connectorAntenna.sy = 0.006000 m;
    connectorAntenna.sz = 0.000600 m;
    connectorAntenna.material = "Brass";
    module Smartphone.Parts.Made.Block connectorLower;
    connectorLower.x = 0.033000 m;
    connectorLower.y = 0.144000 m;
    connectorLower.z = 0.005900 m;
    connectorLower.sx = 0.005000 m;
    connectorLower.sy = 0.003000 m;
    connectorLower.sz = 0.000600 m;
    connectorLower.material = "Brass";
    let List<Solid> logic = [logicBoard.solid, lowerBoard.solid, socChip.solid, ramChip.solid, nandChip.solid, pmic.solid, audioCodec.solid, chargerIC.solid,
      batteryGauge.solid, secureElement.solid, modemC2.solid, rfTransceiver.solid, wifiN1.solid, uwbChip.solid, nfcController.solid, gnssChip.solid,
      powerAmpHigh.solid, powerAmpMid.solid, shieldCanSoC.solid, shieldCanRF.solid, thermalPad.solid,
      connectorDisplay.solid, connectorCamera.solid, connectorAntenna.solid, connectorLower.solid];

    // ---- RF: mmWave antenna module, top and bottom antenna flexes (inset from both sides), two coax cables
    module Smartphone.Parts.Made.Block mmWaveModule;
    mmWaveModule.x = 0.063500 m;
    mmWaveModule.y = 0.022000 m;
    mmWaveModule.z = 0.002400 m;
    mmWaveModule.sx = 0.001800 m;
    mmWaveModule.sy = 0.022000 m;
    mmWaveModule.sz = 0.003400 m;
    mmWaveModule.material = epoxy;
    module Smartphone.Parts.Made.Block antennaFlexTop;
    antennaFlexTop.x = 0.016000 m;
    antennaFlexTop.y = bodyH - 0.00281 m;
    antennaFlexTop.z = 0.005700 m;
    antennaFlexTop.sx = bodyW - 0.032 m;
    antennaFlexTop.sy = 0.001000 m;
    antennaFlexTop.sz = 0.000150 m;
    antennaFlexTop.material = kapton;
    module Smartphone.Parts.Made.Block antennaFlexBottom;
    antennaFlexBottom.x = 0.010000 m;
    antennaFlexBottom.y = 0.001900 m;
    antennaFlexBottom.z = 0.005000 m;
    antennaFlexBottom.sx = bodyW - 0.02 m;
    antennaFlexBottom.sy = 0.002000 m;
    antennaFlexBottom.sz = 0.000150 m;
    antennaFlexBottom.material = kapton;
    let List<Solid> rf = [mmWaveModule.solid, antennaFlexTop.solid, antennaFlexBottom.solid];
    for each coaxX in [0.012 m, 0.040 m] {
      module Smartphone.Parts.Made.Block coaxCable;
      coaxCable.x = coaxX;
      coaxCable.y = 0.099800 m;
      coaxCable.z = 0.006100 m;
      coaxCable.sx = 0.022000 m;
      coaxCable.sy = 0.000600 m;
      coaxCable.sz = 0.000500 m;
      coaxCable.material = "Copper";
      append coaxCable.solid to rf;
    }

    // ---- thermal: vapour chamber over the logic board, graphite sheet over the battery
    module Smartphone.Parts.Made.Block vaporChamber;
    vaporChamber.x = 0.008000 m;
    vaporChamber.y = 0.070000 m;
    vaporChamber.z = 0.007200 m;
    vaporChamber.sx = bodyW - 0.016 m;
    vaporChamber.sy = 0.075500 m;
    vaporChamber.sz = 0.000200 m;
    vaporChamber.material = "Copper";
    module Smartphone.Parts.Made.Block graphiteSheet;
    graphiteSheet.x = 0.006000 m;
    graphiteSheet.y = 0.024000 m;
    graphiteSheet.z = 0.006500 m;
    graphiteSheet.sx = bodyW - 0.012 m;
    graphiteSheet.sy = 0.070000 m;
    graphiteSheet.sz = 0.000150 m;
    graphiteSheet.material = "Carbon Fibre";
    let List<Solid> thermal = [vaporChamber.solid, graphiteSheet.solid];

    // ---- audio: bottom speaker, bottom and top microphones (plus the grille meshes above)
    module Smartphone.Parts.Made.Block speakerBottom;
    speakerBottom.x = 0.012000 m;
    speakerBottom.y = 0.003500 m;
    speakerBottom.z = 0.002300 m;
    speakerBottom.sx = 0.016000 m;
    speakerBottom.sy = 0.012000 m;
    speakerBottom.sz = 0.003800 m;
    speakerBottom.material = "Aluminium 6061";
    module Smartphone.Parts.Made.Block micBottom;
    micBottom.x = 0.025500 m;
    micBottom.y = 0.003500 m;
    micBottom.z = 0.003400 m;
    micBottom.sx = 0.003000 m;
    micBottom.sy = 0.003000 m;
    micBottom.sz = 0.001800 m;
    micBottom.material = epoxy;
    module Smartphone.Parts.Made.Block micTop;
    micTop.x = 0.057500 m;
    micTop.y = 0.142000 m;
    micTop.z = 0.003400 m;
    micTop.sx = 0.003000 m;
    micTop.sy = 0.003000 m;
    micTop.sz = 0.001800 m;
    micTop.material = epoxy;
    let List<Solid> audio = [speakerMeshLeft.solid, speakerMeshRight.solid, speakerBottom.solid, micBottom.solid, micTop.solid];

    // ---- haptics: Taptic Engine and its moving mass
    module Smartphone.Parts.Made.Block tapticEngine;
    tapticEngine.x = 0.038000 m;
    tapticEngine.y = 0.003000 m;
    tapticEngine.z = 0.002300 m;
    tapticEngine.sx = 0.026000 m;
    tapticEngine.sy = 0.014000 m;
    tapticEngine.sz = 0.003800 m;
    tapticEngine.material = "Aluminium 6061";
    module Smartphone.Parts.Made.Block tapticMass;
    tapticMass.x = 0.041000 m;
    tapticMass.y = 0.005000 m;
    tapticMass.z = 0.003000 m;
    tapticMass.sx = 0.020000 m;
    tapticMass.sy = 0.010000 m;
    tapticMass.sz = 0.002200 m;
    tapticMass.material = epoxy;
    let List<Solid> haptics = [tapticEngine.solid, tapticMass.solid];

    // ---- charging: MagSafe coil and ferrite shield on the centre line, eight magnets on a 25 mm circle round them
    module Geometry.Solids.HollowTube chargingCoil;
    chargingCoil.x1 = cx;
    chargingCoil.y1 = magsafeY;
    chargingCoil.z1 = 0.000850 m;
    chargingCoil.x2 = cx;
    chargingCoil.y2 = magsafeY;
    chargingCoil.z2 = 0.001650 m;
    chargingCoil.radius = 0.021000 m;
    chargingCoil.wall = 0.006000 m;
    chargingCoil.material = "Copper";
    module Smartphone.Parts.Made.Rod ferriteShield;
    ferriteShield.x1 = cx;
    ferriteShield.y1 = magsafeY;
    ferriteShield.z1 = 0.001650 m;
    ferriteShield.x2 = cx;
    ferriteShield.y2 = magsafeY;
    ferriteShield.z2 = 0.001950 m;
    ferriteShield.radius = 0.022000 m;
    ferriteShield.material = magnet;
    let List<Solid> charging = [chargingCoil.solid, ferriteShield.solid];
    for each k in range(8) {
      let Angle t = k * 45 deg;
      module Smartphone.Parts.Made.Rod magsafeMagnet;
      magsafeMagnet.x1 = cx + 0.025 m * cos(t);
      magsafeMagnet.y1 = magsafeY + 0.025 m * sin(t);
      magsafeMagnet.z1 = 0.000900 m;
      magsafeMagnet.x2 = cx + 0.025 m * cos(t);
      magsafeMagnet.y2 = magsafeY + 0.025 m * sin(t);
      magsafeMagnet.z2 = 0.001950 m;
      magsafeMagnet.radius = 0.001700 m;
      magsafeMagnet.material = magnet;
      append magsafeMagnet.solid to charging;
    }

    // ---- sensors on the boards: IMU, magnetometer, barometer, rear ambient-light sensor
    module Smartphone.Parts.Made.Block imu;
    imu.x = 0.024000 m;
    imu.y = 0.114000 m;
    imu.z = 0.005950 m;
    imu.sx = 0.003000 m;
    imu.sy = 0.003000 m;
    imu.sz = 0.000800 m;
    imu.material = epoxy;
    module Smartphone.Parts.Made.Block magnetometer;
    magnetometer.x = 0.050490 m;
    magnetometer.y = 0.003280 m;
    magnetometer.z = 0.005700 m;
    magnetometer.sx = 0.002500 m;
    magnetometer.sy = 0.002500 m;
    magnetometer.sz = 0.000800 m;
    magnetometer.material = epoxy;
    module Smartphone.Parts.Made.Block barometer;
    barometer.x = 0.060000 m;
    barometer.y = 0.132000 m;
    barometer.z = 0.005950 m;
    barometer.sx = 0.003000 m;
    barometer.sy = 0.003000 m;
    barometer.sz = 0.000900 m;
    barometer.material = epoxy;
    module Smartphone.Parts.Made.Block ambientLightRear;
    ambientLightRear.x = 0.060000 m;
    ambientLightRear.y = 0.140000 m;
    ambientLightRear.z = 0.005950 m;
    ambientLightRear.sx = 0.003000 m;
    ambientLightRear.sy = 0.003000 m;
    ambientLightRear.sz = 0.000500 m;
    ambientLightRear.material = epoxy;
    let List<Solid> sensors = [imu.solid, magnetometer.solid, barometer.solid, ambientLightRear.solid];

    // ---- connector cowlings: a steel cover over each board connector, held by one screw near its far edge
    // in this order: display, camera, mmWave, logic board, battery, front camera, USB-C, back glass
    let List<Solid> connectors = [];
    let List<Length> cowlingX = [0.021 m, 0.009 m, 0.055 m, 0.0315 m, 0.0325 m, cx + 0.009 m, cx - 0.006 m, cx - 0.005 m];
    let List<Length> cowlingY = [0.1009 m, 0.1009 m, 0.1009 m, 0.143 m, 0.0988 m, islandY - 0.0075 m, 0.010 m, 0.0986 m];
    let List<Length> cowlingZ = [0.0065 m, 0.0065 m, 0.0065 m, 0.0065 m, 0.006 m, bodyT - 0.00175 m, 0.0047 m, 0.0021 m];
    let List<Length> cowlingSX = [0.006 m, 0.006 m, 0.006 m, 0.008 m, 0.008 m, 0.006 m, 0.012 m, 0.010 m];
    let List<Length> cowlingSY = [0.008 m, 0.008 m, 0.008 m, 0.005 m, 0.0046 m, 0.004 m, 0.0032 m, 0.0038 m];
    for each n in range(8) {
      module Smartphone.Parts.Made.Block cowling;
      cowling.x = cowlingX[n];
      cowling.y = cowlingY[n];
      cowling.z = cowlingZ[n];
      cowling.sx = cowlingSX[n];
      cowling.sy = cowlingSY[n];
      cowling.sz = 0.000250 m;
      cowling.material = steel304;
      module Smartphone.Parts.Made.Rod cowlingScrew;
      cowlingScrew.x1 = cowlingX[n] + cowlingSX[n] / 2;
      cowlingScrew.y1 = cowlingY[n] + cowlingSY[n] - 0.0009 m;
      cowlingScrew.z1 = cowlingZ[n] + 0.00025 m;
      cowlingScrew.x2 = cowlingX[n] + cowlingSX[n] / 2;
      cowlingScrew.y2 = cowlingY[n] + cowlingSY[n] - 0.0009 m;
      cowlingScrew.z2 = cowlingZ[n] + 0.0007 m;
      cowlingScrew.radius = 0.000450 m;
      cowlingScrew.material = "Steel";
      append cowling.solid to connectors;
      append cowlingScrew.solid to connectors;
    }
    // Back glass flex and connector, the two USB-C board connectors, ambient-light and SIM connectors
    module Smartphone.Parts.Made.Block backGlassFlex;
    backGlassFlex.x = cx - 0.004 m;
    backGlassFlex.y = 0.060000 m;
    backGlassFlex.z = 0.001970 m;
    backGlassFlex.sx = 0.008000 m;
    backGlassFlex.sy = 0.038600 m;
    backGlassFlex.sz = 0.000120 m;
    backGlassFlex.material = kapton;
    module Smartphone.Parts.Made.Block backGlassConnector;
    backGlassConnector.x = cx - 0.004 m;
    backGlassConnector.y = 0.099000 m;
    backGlassConnector.z = 0.002000 m;
    backGlassConnector.sx = 0.008000 m;
    backGlassConnector.sy = 0.002200 m;
    backGlassConnector.sz = 0.000200 m;
    backGlassConnector.material = "Brass";
    module Smartphone.Parts.Made.Block usbcConnectorA;
    usbcConnectorA.x = cx - 0.007 m;
    usbcConnectorA.y = 0.008200 m;
    usbcConnectorA.z = 0.004400 m;
    usbcConnectorA.sx = 0.004000 m;
    usbcConnectorA.sy = 0.002200 m;
    usbcConnectorA.sz = 0.000300 m;
    usbcConnectorA.material = "Brass";
    module Smartphone.Parts.Made.Block usbcConnectorB;
    usbcConnectorB.x = cx + 0.003 m;
    usbcConnectorB.y = 0.008200 m;
    usbcConnectorB.z = 0.004400 m;
    usbcConnectorB.sx = 0.004000 m;
    usbcConnectorB.sy = 0.002200 m;
    usbcConnectorB.sz = 0.000300 m;
    usbcConnectorB.material = "Brass";
    module Smartphone.Parts.Made.Block ambientLightConnector;
    ambientLightConnector.x = 0.058000 m;
    ambientLightConnector.y = 0.139000 m;
    ambientLightConnector.z = 0.006000 m;
    ambientLightConnector.sx = 0.004000 m;
    ambientLightConnector.sy = 0.003000 m;
    ambientLightConnector.sz = 0.000500 m;
    ambientLightConnector.material = "Brass";
    module Smartphone.Parts.Made.Block simConnector;
    simConnector.x = 0.001300 m;
    simConnector.y = 0.027420 m;
    simConnector.z = 0.003100 m;
    simConnector.sx = 0.003000 m;
    simConnector.sy = 0.016800 m;
    simConnector.sz = 0.002400 m;
    simConnector.material = "Brass";
    append backGlassFlex.solid to connectors;
    append backGlassConnector.solid to connectors;
    append usbcConnectorA.solid to connectors;
    append usbcConnectorB.solid to connectors;
    append ambientLightConnector.solid to connectors;
    append simConnector.solid to connectors;
    // Grounding springs: three against each side wall, one against the bottom wall
    for each springX in [0.002 m, bodyW - 0.0035 m] {
      for each springY in [0.110 m, 0.060 m, 0.030 m] {
        module Smartphone.Parts.Made.Block sideSpring;
        sideSpring.x = springX;
        sideSpring.y = springY;
        sideSpring.z = 0.003900 m;
        sideSpring.sx = 0.001500 m;
        sideSpring.sy = 0.005000 m;
        sideSpring.sz = 0.000500 m;
        sideSpring.material = "Stainless Steel";
        append sideSpring.solid to connectors;
      }
    }
    module Smartphone.Parts.Made.Block bottomSpring;
    bottomSpring.x = cx - 0.002 m;
    bottomSpring.y = 0.003000 m;
    bottomSpring.z = 0.003900 m;
    bottomSpring.sx = 0.004000 m;
    bottomSpring.sy = 0.001500 m;
    bottomSpring.sz = 0.000500 m;
    bottomSpring.material = "Stainless Steel";
    // Microphone adhesive gasket and Taptic Engine foam
    module Smartphone.Parts.Made.Block micAdhesiveGasket;
    micAdhesiveGasket.x = 0.025000 m;
    micAdhesiveGasket.y = 0.003000 m;
    micAdhesiveGasket.z = 0.003150 m;
    micAdhesiveGasket.sx = 0.004000 m;
    micAdhesiveGasket.sy = 0.004000 m;
    micAdhesiveGasket.sz = 0.000250 m;
    micAdhesiveGasket.material = "Foam";
    module Smartphone.Parts.Made.Block tapticFoam;
    tapticFoam.x = 0.037000 m;
    tapticFoam.y = 0.004000 m;
    tapticFoam.z = 0.006100 m;
    tapticFoam.sx = 0.025000 m;
    tapticFoam.sy = 0.013500 m;
    tapticFoam.sz = 0.000400 m;
    tapticFoam.material = "Foam";
    append bottomSpring.solid to connectors;
    append micAdhesiveGasket.solid to connectors;
    append tapticFoam.solid to connectors;

    // ---- enclosure: the housing, the pear logo, the antenna bands, the back glass and its gasket, the two ribs
    let List<Solid> enclosure = [housing.solid];
    for each piece in logo { append piece to enclosure; }
    for each piece in bands { append piece to enclosure; }
    append backGlassPanel.solid to enclosure;
    append backGasket.solid to enclosure;
    for each piece in ribs { append piece to enclosure; }
  }
}

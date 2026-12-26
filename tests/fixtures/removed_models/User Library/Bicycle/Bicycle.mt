MT Bicycle {
  descriptor { generatedBy "tools/models/gen_bicycle.py"; role Assembly; version "0.1"; usage Instance; }
  about { summary "Parametric road bicycle, an assembly of sub-assemblies each drawn in its own frame (Parts/Made/): welded diamond frame, fork, cockpit, saddle, drivetrain, disc brakes, accessories, two spoked wheels and a 112-pitch chain. The frame is grounded and every other part sits on it by a joint: the fork, cockpit, front brake and front accessories turn about the steering axis (steerAngle), the saddle slides along the seat tube (seatpostHeight), the cranks turn in the bottom bracket (crankAngle) with the pedals level on their spindles, and the wheels spin on their axles. The front axle is set by the fork rake, so the wheelbase follows from the rake, the head tube and the wheel size (1.00 m by default). Metres; x runs rear to front, y is lateral (+y drive side), z is up."; }
  outputs {
    output List<Solid> frame source steps.frameParts;
    output List<Solid> fork source steps.forkParts;
    output List<Solid> cockpit source steps.cockpitOnSteerer.solids;
    output List<Solid> saddle source steps.saddleInSeatTube.solids;
    output List<Solid> drivetrain source steps.drivetrain;
    output List<Solid> brakes source steps.brakes;
    output List<Solid> accessories source steps.accessories;
    output List<Solid> rearWheel source steps.rearWheelOnAxle.solids;
    output List<Solid> frontWheel source steps.frontWheelSteered.solids;
    output List<Solid> chain source steps.chain;
  }
  parameters {
    parameter Length rake domain [0.02 m,0.07 m] default 0.0455 m;
    parameter Length wheelR domain [0.2 m,0.45 m] default 0.34 m;
    parameter Length bbX domain [0.3 m,0.6 m] default 0.41 m;
    parameter Length bbDrop domain [0 m,0.15 m] default 0.07 m;
    parameter Length seatLen domain [0.35 m,0.75 m] default 0.56 m;
    parameter Angle seatAngle domain [60 deg,85 deg] default 73.5 deg;
    parameter Length headTopX domain [0.6 m,1.1 m] default 0.795 m;
    parameter Length headTopZ domain [0.6 m,1.0 m] default 0.855 m;
    parameter Angle headAngle domain [60 deg,85 deg] default 73 deg;
    parameter Length headLen domain [0.08 m,0.3 m] default 0.17 m;
    parameter Length crankLen domain [0.14 m,0.2 m] default 0.1725 m;
    parameter Angle crankAngle domain [-90 deg,90 deg] default -25 deg;
    parameter Integer wheelSegments domain [8,48] default 24;
    parameter Angle steerAngle domain [-60 deg,60 deg] default 0 deg;
    parameter Length seatpostHeight domain [-0.08 m,0.08 m] default 0 m;
    parameter Angle rearWheelSpin domain [-360 deg,360 deg] default 0 deg;
    parameter Angle frontWheelSpin domain [-360 deg,360 deg] default 0 deg;
    parameter Integer detail domain [1,3] default 3;
  }
  steps {
    let Length az = inputs.wheelR;
    let Length bbx = inputs.bbX;
    let Length bbz = inputs.wheelR - inputs.bbDrop;
    let Length hbx = inputs.headTopX + inputs.headLen * cos(inputs.headAngle);
    let Length hbz = inputs.headTopZ - inputs.headLen * sin(inputs.headAngle);
    let Length axleToCrown = (hbz - az + inputs.rake * cos(inputs.headAngle)) / sin(inputs.headAngle);
    let Length fx = hbx + axleToCrown * cos(inputs.headAngle) + inputs.rake * sin(inputs.headAngle);
    // the steering axis (up the head tube) and the seat tube axis, as directions in the side view
    let Real steerX = 0 - cos(inputs.headAngle);
    let Real steerZ = sin(inputs.headAngle);
    let Real seatX = 0 - cos(inputs.seatAngle);
    let Real seatZ = sin(inputs.seatAngle);
    // ---- the parts, each drawn in its own frame
    module Bicycle.Parts.Made.Frame frame;
    module Bicycle.Parts.Made.Fork fork;
    module Bicycle.Parts.Made.Cockpit cockpit;
    module Bicycle.Parts.Made.Saddle saddle;
    module Bicycle.Parts.Made.DrivetrainStatic bbStatic;
    module Bicycle.Parts.Made.Cranks cranks;
    module Bicycle.Parts.Made.Pedal rightPedal;
    module Bicycle.Parts.Made.Pedal leftPedal;
    module Bicycle.Parts.Made.BrakeFront brakeFront;
    module Bicycle.Parts.Made.BrakeRear brakeRear;
    module Bicycle.Parts.Made.BrakeHoses brakeHoses;
    module Bicycle.Parts.Made.AccessoriesFrame accFrame;
    module Bicycle.Parts.Made.AccessoriesCockpit accCockpit;
    module Bicycle.Parts.Made.AccessoriesFork accFork;
    module Bicycle.Parts.Made.CableHousings cableHousings;
    module Bicycle.Parts.Made.Wheel rearWheel;
    module Bicycle.Parts.Made.Wheel frontWheel;
    frame.wheelR = inputs.wheelR;
    frame.bbX = inputs.bbX;
    frame.bbDrop = inputs.bbDrop;
    frame.seatLen = inputs.seatLen;
    frame.seatAngle = inputs.seatAngle;
    frame.headTopX = inputs.headTopX;
    frame.headTopZ = inputs.headTopZ;
    frame.headAngle = inputs.headAngle;
    frame.headLen = inputs.headLen;
    fork.rake = inputs.rake;
    fork.headAngle = inputs.headAngle;
    fork.headLen = inputs.headLen;
    fork.axleToCrown = axleToCrown;
    cockpit.headTopX = inputs.headTopX;
    cockpit.headTopZ = inputs.headTopZ;
    cockpit.headAngle = inputs.headAngle;
    cockpit.headLen = inputs.headLen;
    saddle.wheelR = inputs.wheelR;
    saddle.bbX = inputs.bbX;
    saddle.bbDrop = inputs.bbDrop;
    saddle.seatLen = inputs.seatLen;
    saddle.seatAngle = inputs.seatAngle;
    bbStatic.wheelR = inputs.wheelR;
    bbStatic.bbX = inputs.bbX;
    bbStatic.bbDrop = inputs.bbDrop;
    bbStatic.seatAngle = inputs.seatAngle;
    cranks.crankLen = inputs.crankLen;
    brakeFront.rake = inputs.rake;
    brakeFront.wheelR = inputs.wheelR;
    brakeFront.headTopX = inputs.headTopX;
    brakeFront.headTopZ = inputs.headTopZ;
    brakeFront.headAngle = inputs.headAngle;
    brakeFront.headLen = inputs.headLen;
    brakeRear.wheelR = inputs.wheelR;
    brakeHoses.rake = inputs.rake;
    brakeHoses.wheelR = inputs.wheelR;
    brakeHoses.bbX = inputs.bbX;
    brakeHoses.bbDrop = inputs.bbDrop;
    brakeHoses.seatLen = inputs.seatLen;
    brakeHoses.seatAngle = inputs.seatAngle;
    brakeHoses.headTopX = inputs.headTopX;
    brakeHoses.headTopZ = inputs.headTopZ;
    brakeHoses.headAngle = inputs.headAngle;
    brakeHoses.headLen = inputs.headLen;
    accFrame.wheelR = inputs.wheelR;
    accFrame.bbX = inputs.bbX;
    accFrame.bbDrop = inputs.bbDrop;
    accFrame.seatLen = inputs.seatLen;
    accFrame.seatAngle = inputs.seatAngle;
    accFrame.headTopX = inputs.headTopX;
    accFrame.headTopZ = inputs.headTopZ;
    accFrame.headAngle = inputs.headAngle;
    accFrame.headLen = inputs.headLen;
    accCockpit.headTopX = inputs.headTopX;
    accCockpit.headTopZ = inputs.headTopZ;
    accCockpit.headAngle = inputs.headAngle;
    accCockpit.headLen = inputs.headLen;
    accFork.rake = inputs.rake;
    accFork.wheelR = inputs.wheelR;
    accFork.headTopX = inputs.headTopX;
    accFork.headTopZ = inputs.headTopZ;
    accFork.headAngle = inputs.headAngle;
    accFork.headLen = inputs.headLen;
    cableHousings.wheelR = inputs.wheelR;
    cableHousings.bbX = inputs.bbX;
    cableHousings.bbDrop = inputs.bbDrop;
    cableHousings.headTopX = inputs.headTopX;
    cableHousings.headTopZ = inputs.headTopZ;
    cableHousings.headAngle = inputs.headAngle;
    cableHousings.headLen = inputs.headLen;
    rightPedal.hand = "right";
    leftPedal.hand = "left";
    rearWheel.cx = 0 m;
    rearWheel.cz = 0 m;
    rearWheel.cogs = 10;
    rearWheel.segments = inputs.wheelSegments;
    rearWheel.detail = inputs.detail;
    rearWheel.tyreRadius = inputs.wheelR - 0.0145 m; rearWheel.rimRadius = inputs.wheelR - 0.0505 m;
    frontWheel.cx = 0 m;
    frontWheel.cz = 0 m;
    frontWheel.cogs = 0;
    frontWheel.segments = inputs.wheelSegments;
    frontWheel.detail = inputs.detail;
    frontWheel.tyreRadius = inputs.wheelR - 0.0145 m; frontWheel.rimRadius = inputs.wheelR - 0.0505 m;
    // ---- the chain: pin centres round the rings, cog and jockeys; detail 3 every link plate (in slices), 2 one swept band through the pins, 1 none
    module Bicycle.Parts.Made.ChainPath chainPath;
    chainPath.wheelR = inputs.wheelR; chainPath.bbX = inputs.bbX; chainPath.bbDrop = inputs.bbDrop;
    let List<Solid> chainLinks = [];
    if inputs.detail >= 3 {
      for each slice in range(14) {
        module Bicycle.Parts.Made.ChainLinks chainSlice;
        chainSlice.pins = chainPath.pins;
        chainSlice.firstPair = slice * 4;
        chainSlice.pairs = 4;
        chainSlice.cy = 0.0473 m;
        for each piece in chainSlice.parts { append piece to chainLinks; }
      }
    } else {
      if inputs.detail == 2 {
        module Bicycle.Parts.Made.ChainBand chainBand;
        chainBand.pins = chainPath.pins; chainBand.radius = 0.0035 m;
        append chainBand.solid to chainLinks;
      }
    }
    // ---- where the parts sit, in the bike's coordinates
    module Geometry.Points.PointXYZ partOrigin;
    partOrigin.x = 0 m;
    partOrigin.y = 0 m;
    partOrigin.z = 0 m;
    module Geometry.Points.PointXYZ rearAxle;
    rearAxle.x = 0 m;
    rearAxle.y = 0 m;
    rearAxle.z = az;
    module Geometry.Points.PointXYZ frontAxle;
    frontAxle.x = fx;
    frontAxle.y = 0 m;
    frontAxle.z = az;
    module Geometry.Points.PointXYZ headBottom;
    headBottom.x = hbx;
    headBottom.y = 0 m;
    headBottom.z = hbz;
    module Geometry.Points.PointXYZ bottomBracket;
    bottomBracket.x = bbx;
    bottomBracket.y = 0 m;
    bottomBracket.z = bbz;
    // the pedal spindles at the crank faces (75 mm out), where the turned cranks hold them
    module Geometry.Points.PointXYZ rightPedalEye;
    rightPedalEye.x = bbx + inputs.crankLen * cos(inputs.crankAngle);
    rightPedalEye.y = 0.075 m;
    rightPedalEye.z = bbz + inputs.crankLen * sin(inputs.crankAngle);
    module Geometry.Points.PointXYZ leftPedalEye;
    leftPedalEye.x = bbx - inputs.crankLen * cos(inputs.crankAngle);
    leftPedalEye.y = -0.075 m;
    leftPedalEye.z = bbz - inputs.crankLen * sin(inputs.crankAngle);
    // ---- the frame is the base: its welded body and its fittings are grounded where they are drawn
    module Geometry.Joints.RigidJoint frameGround;
    frameGround.solid = frame.body;
    frameGround.fromPoint = partOrigin.point;
    frameGround.fromNx = 0;
    frameGround.fromNy = 0;
    frameGround.fromNz = 1;
    frameGround.toPoint = partOrigin.point;
    frameGround.toNx = 0;
    frameGround.toNy = 0;
    frameGround.toNz = 1;
    module Geometry.Joints.JointOrigin frameOrigin;   // the frame's own origin
    frameOrigin.solid = frameGround.solid; frameOrigin.at = partOrigin.point; frameOrigin.name = "partOrigin";
    frameOrigin.nx = 0; frameOrigin.ny = 0; frameOrigin.nz = 1;
    module Geometry.Joints.RigidJoint frameFittings;
    frameFittings.solids = frame.fittings;
    frameFittings.fromPoint = partOrigin.point;
    frameFittings.fromNx = 0;
    frameFittings.fromNy = 0;
    frameFittings.fromNz = 1;
    frameFittings.toPoint = partOrigin.point;
    frameFittings.toNx = 0;
    frameFittings.toNy = 0;
    frameFittings.toNz = 1;
    // the hoses and gear cables at their rest route and the chain round its sprockets (detail 2 and 3) are drawn in the bike's
    // coordinates, fixed to the frame
    module Geometry.Joints.RigidJoint brakeHosesOnFrame;
    brakeHosesOnFrame.solids = brakeHoses.parts; brakeHosesOnFrame.parent = frameOrigin.solid;
    brakeHosesOnFrame.fromPoint = partOrigin.point;
    brakeHosesOnFrame.fromNx = 0;
    brakeHosesOnFrame.fromNy = 0;
    brakeHosesOnFrame.fromNz = 1;
    brakeHosesOnFrame.toPoint = frameOrigin.point;
    brakeHosesOnFrame.toNx = 0;
    brakeHosesOnFrame.toNy = 0;
    brakeHosesOnFrame.toNz = 1;
    module Geometry.Joints.RigidJoint cableHousingsOnFrame;
    cableHousingsOnFrame.solids = cableHousings.parts; cableHousingsOnFrame.parent = frameOrigin.solid;
    cableHousingsOnFrame.fromPoint = partOrigin.point;
    cableHousingsOnFrame.fromNx = 0;
    cableHousingsOnFrame.fromNy = 0;
    cableHousingsOnFrame.fromNz = 1;
    cableHousingsOnFrame.toPoint = frameOrigin.point;
    cableHousingsOnFrame.toNx = 0;
    cableHousingsOnFrame.toNy = 0;
    cableHousingsOnFrame.toNz = 1;
    let List<Solid> chain = [];
    if inputs.detail >= 2 {
      module Geometry.Joints.RigidJoint chainOnFrame;
      chainOnFrame.solids = chainLinks; chainOnFrame.parent = frameOrigin.solid;
      chainOnFrame.fromPoint = partOrigin.point;
      chainOnFrame.fromNx = 0;
      chainOnFrame.fromNy = 0;
      chainOnFrame.fromNz = 1;
      chainOnFrame.toPoint = frameOrigin.point;
      chainOnFrame.toNx = 0;
      chainOnFrame.toNy = 0;
      chainOnFrame.toNz = 1;
      for each piece in chainOnFrame.solids { append piece to chain; }
    }
    // ---- rear: the wheel spins on the axle in the dropouts; the rear caliper is fixed at the axle
    module Geometry.Joints.JointOrigin rearAxleSeat;   // the rear axle, across the dropouts
    rearAxleSeat.solid = frameGround.solid; rearAxleSeat.at = rearAxle.point; rearAxleSeat.name = "rearAxle";
    rearAxleSeat.nx = 0; rearAxleSeat.ny = 1; rearAxleSeat.nz = 0;
    module Geometry.Joints.RevoluteJoint rearWheelOnAxle;
    rearWheelOnAxle.solids = rearWheel.parts; rearWheelOnAxle.parent = rearAxleSeat.solid;
    rearWheelOnAxle.fromPoint = partOrigin.point;
    rearWheelOnAxle.fromNx = 0;
    rearWheelOnAxle.fromNy = 1;
    rearWheelOnAxle.fromNz = 0;
    rearWheelOnAxle.toPoint = rearAxleSeat.point;
    rearWheelOnAxle.toNx = 0;
    rearWheelOnAxle.toNy = 1;
    rearWheelOnAxle.toNz = 0;
    rearWheelOnAxle.angle = inputs.rearWheelSpin;
    module Geometry.Joints.RigidJoint brakeRearOnDropout;
    brakeRearOnDropout.solids = brakeRear.parts; brakeRearOnDropout.parent = rearAxleSeat.solid;
    brakeRearOnDropout.fromPoint = partOrigin.point;
    brakeRearOnDropout.fromNx = 0;
    brakeRearOnDropout.fromNy = 1;
    brakeRearOnDropout.fromNz = 0;
    brakeRearOnDropout.toPoint = rearAxleSeat.point;
    brakeRearOnDropout.toNx = 0;
    brakeRearOnDropout.toNy = 1;
    brakeRearOnDropout.toNz = 0;
    // ---- steering: the fork's steerer turns in the head tube; the rest of the fork, the cockpit, the front caliper and the front accessories
    //      hang on the steerer. Each turns by steerAngle itself: a joint's frame is in the bike, not on its parent (kernel finding F3)
    module Geometry.Joints.JointOrigin headSeat;   // the steering axis, at the head tube bottom
    headSeat.solid = frameGround.solid; headSeat.at = headBottom.point; headSeat.name = "headBottom";
    headSeat.nx = steerX; headSeat.ny = 0; headSeat.nz = steerZ;
    module Geometry.Joints.RevoluteJoint forkInHead;
    forkInHead.solid = fork.steerer; forkInHead.parent = headSeat.solid;
    forkInHead.fromPoint = partOrigin.point;
    forkInHead.fromNx = 0;
    forkInHead.fromNy = 0;
    forkInHead.fromNz = 1;
    forkInHead.toPoint = headSeat.point;
    forkInHead.toNx = steerX;
    forkInHead.toNy = 0;
    forkInHead.toNz = steerZ;
    forkInHead.angle = inputs.steerAngle;
    module Geometry.Joints.JointOrigin steererSeat;   // the steerer, on the steering axis
    steererSeat.solid = forkInHead.solid; steererSeat.at = headBottom.point; steererSeat.name = "headBottom";
    steererSeat.nx = steerX; steererSeat.ny = 0; steererSeat.nz = steerZ;
    module Geometry.Joints.RevoluteJoint forkOnSteerer;
    forkOnSteerer.solids = fork.parts; forkOnSteerer.parent = steererSeat.solid;
    forkOnSteerer.fromPoint = partOrigin.point;
    forkOnSteerer.fromNx = 0;
    forkOnSteerer.fromNy = 0;
    forkOnSteerer.fromNz = 1;
    forkOnSteerer.toPoint = steererSeat.point;
    forkOnSteerer.toNx = steerX;
    forkOnSteerer.toNy = 0;
    forkOnSteerer.toNz = steerZ;
    forkOnSteerer.angle = inputs.steerAngle;
    module Geometry.Joints.RevoluteJoint cockpitOnSteerer;
    cockpitOnSteerer.solids = cockpit.parts; cockpitOnSteerer.parent = steererSeat.solid;
    cockpitOnSteerer.fromPoint = partOrigin.point;
    cockpitOnSteerer.fromNx = 0;
    cockpitOnSteerer.fromNy = 0;
    cockpitOnSteerer.fromNz = 1;
    cockpitOnSteerer.toPoint = steererSeat.point;
    cockpitOnSteerer.toNx = steerX;
    cockpitOnSteerer.toNy = 0;
    cockpitOnSteerer.toNz = steerZ;
    cockpitOnSteerer.angle = inputs.steerAngle;
    module Geometry.Joints.RevoluteJoint brakeFrontOnFork;
    brakeFrontOnFork.solids = brakeFront.parts; brakeFrontOnFork.parent = steererSeat.solid;
    brakeFrontOnFork.fromPoint = partOrigin.point;
    brakeFrontOnFork.fromNx = 0;
    brakeFrontOnFork.fromNy = 0;
    brakeFrontOnFork.fromNz = 1;
    brakeFrontOnFork.toPoint = steererSeat.point;
    brakeFrontOnFork.toNx = steerX;
    brakeFrontOnFork.toNy = 0;
    brakeFrontOnFork.toNz = steerZ;
    brakeFrontOnFork.angle = inputs.steerAngle;
    module Geometry.Joints.RevoluteJoint lightAndBellOnBar;
    lightAndBellOnBar.solids = accCockpit.parts; lightAndBellOnBar.parent = steererSeat.solid;
    lightAndBellOnBar.fromPoint = partOrigin.point;
    lightAndBellOnBar.fromNx = 0;
    lightAndBellOnBar.fromNy = 0;
    lightAndBellOnBar.fromNz = 1;
    lightAndBellOnBar.toPoint = steererSeat.point;
    lightAndBellOnBar.toNx = steerX;
    lightAndBellOnBar.toNy = 0;
    lightAndBellOnBar.toNz = steerZ;
    lightAndBellOnBar.angle = inputs.steerAngle;
    module Geometry.Joints.RevoluteJoint frontGuardOnFork;
    frontGuardOnFork.solids = accFork.parts; frontGuardOnFork.parent = steererSeat.solid;
    frontGuardOnFork.fromPoint = partOrigin.point;
    frontGuardOnFork.fromNx = 0;
    frontGuardOnFork.fromNy = 0;
    frontGuardOnFork.fromNz = 1;
    frontGuardOnFork.toPoint = steererSeat.point;
    frontGuardOnFork.toNx = steerX;
    frontGuardOnFork.toNy = 0;
    frontGuardOnFork.toNz = steerZ;
    frontGuardOnFork.angle = inputs.steerAngle;
    // the front wheel spins on the axle in the fork dropouts, then turns with the fork
    module Geometry.Joints.JointOrigin frontAxleSeat;   // the front axle, across the fork dropouts
    frontAxleSeat.solid = forkInHead.solid; frontAxleSeat.at = frontAxle.point; frontAxleSeat.name = "frontAxle";
    frontAxleSeat.nx = 0; frontAxleSeat.ny = 1; frontAxleSeat.nz = 0;
    module Geometry.Joints.RevoluteJoint frontWheelOnAxle;
    frontWheelOnAxle.solids = frontWheel.parts; frontWheelOnAxle.parent = frontAxleSeat.solid;
    frontWheelOnAxle.fromPoint = partOrigin.point;
    frontWheelOnAxle.fromNx = 0;
    frontWheelOnAxle.fromNy = 1;
    frontWheelOnAxle.fromNz = 0;
    frontWheelOnAxle.toPoint = frontAxleSeat.point;
    frontWheelOnAxle.toNx = 0;
    frontWheelOnAxle.toNy = 1;
    frontWheelOnAxle.toNz = 0;
    frontWheelOnAxle.angle = inputs.frontWheelSpin;
    module Geometry.Joints.RevoluteJoint frontWheelSteered;
    frontWheelSteered.solids = frontWheelOnAxle.solids; frontWheelSteered.parent = steererSeat.solid;
    frontWheelSteered.fromPoint = headBottom.point;
    frontWheelSteered.fromNx = steerX;
    frontWheelSteered.fromNy = 0;
    frontWheelSteered.fromNz = steerZ;
    frontWheelSteered.toPoint = steererSeat.point;
    frontWheelSteered.toNx = steerX;
    frontWheelSteered.toNy = 0;
    frontWheelSteered.toNz = steerZ;
    frontWheelSteered.angle = inputs.steerAngle;
    // ---- the seatpost and saddle slide along the seat tube
    module Geometry.Joints.JointOrigin seatTubeSeat;   // the seat tube axis, from the bottom bracket
    seatTubeSeat.solid = frameGround.solid; seatTubeSeat.at = bottomBracket.point; seatTubeSeat.name = "bottomBracket";
    seatTubeSeat.nx = seatX; seatTubeSeat.ny = 0; seatTubeSeat.nz = seatZ;
    module Geometry.Joints.SliderJoint saddleInSeatTube;
    saddleInSeatTube.solids = saddle.parts; saddleInSeatTube.parent = seatTubeSeat.solid;
    saddleInSeatTube.fromPoint = partOrigin.point;
    saddleInSeatTube.fromNx = 0;
    saddleInSeatTube.fromNy = 0;
    saddleInSeatTube.fromNz = 1;
    saddleInSeatTube.toPoint = seatTubeSeat.point;
    saddleInSeatTube.toNx = seatX;
    saddleInSeatTube.toNy = 0;
    saddleInSeatTube.toNz = seatZ;
    saddleInSeatTube.offset = inputs.seatpostHeight;
    // ---- drivetrain: chainrings, derailleurs and the bottle cage are fixed at the bottom bracket; the cranks turn in it and the pedals
    //      stay level on their spindles
    module Geometry.Joints.JointOrigin bracketSeat;   // the bottom bracket axle
    bracketSeat.solid = frameGround.solid; bracketSeat.at = bottomBracket.point; bracketSeat.name = "bottomBracket";
    bracketSeat.nx = 0; bracketSeat.ny = 1; bracketSeat.nz = 0;
    module Geometry.Joints.RigidJoint drivetrainOnBracket;
    drivetrainOnBracket.solids = bbStatic.parts; drivetrainOnBracket.parent = bracketSeat.solid;
    drivetrainOnBracket.fromPoint = partOrigin.point;
    drivetrainOnBracket.fromNx = 0;
    drivetrainOnBracket.fromNy = 1;
    drivetrainOnBracket.fromNz = 0;
    drivetrainOnBracket.toPoint = bracketSeat.point;
    drivetrainOnBracket.toNx = 0;
    drivetrainOnBracket.toNy = 1;
    drivetrainOnBracket.toNz = 0;
    module Geometry.Joints.RigidJoint bottleAndGuardsOnFrame;
    bottleAndGuardsOnFrame.solids = accFrame.parts; bottleAndGuardsOnFrame.parent = bracketSeat.solid;
    bottleAndGuardsOnFrame.fromPoint = partOrigin.point;
    bottleAndGuardsOnFrame.fromNx = 0;
    bottleAndGuardsOnFrame.fromNy = 1;
    bottleAndGuardsOnFrame.fromNz = 0;
    bottleAndGuardsOnFrame.toPoint = bracketSeat.point;
    bottleAndGuardsOnFrame.toNx = 0;
    bottleAndGuardsOnFrame.toNy = 1;
    bottleAndGuardsOnFrame.toNz = 0;
    module Geometry.Joints.RevoluteJoint cranksOnBracket;
    cranksOnBracket.solid = cranks.rightArm; cranksOnBracket.parent = bracketSeat.solid;
    cranksOnBracket.fromPoint = partOrigin.point;
    cranksOnBracket.fromNx = 0;
    cranksOnBracket.fromNy = 1;
    cranksOnBracket.fromNz = 0;
    cranksOnBracket.toPoint = bracketSeat.point;
    cranksOnBracket.toNx = 0;
    cranksOnBracket.toNy = 1;
    cranksOnBracket.toNz = 0;
    cranksOnBracket.angle = 0 deg - inputs.crankAngle;
    module Geometry.Joints.JointOrigin crankSeat;   // the right crank arm, on the axle
    crankSeat.solid = cranksOnBracket.solid; crankSeat.at = bottomBracket.point; crankSeat.name = "bottomBracket";
    crankSeat.nx = 0; crankSeat.ny = 1; crankSeat.nz = 0;
    module Geometry.Joints.RevoluteJoint cranksOnArm;
    cranksOnArm.solids = cranks.parts; cranksOnArm.parent = crankSeat.solid;
    cranksOnArm.fromPoint = partOrigin.point;
    cranksOnArm.fromNx = 0;
    cranksOnArm.fromNy = 1;
    cranksOnArm.fromNz = 0;
    cranksOnArm.toPoint = crankSeat.point;
    cranksOnArm.toNx = 0;
    cranksOnArm.toNy = 1;
    cranksOnArm.toNz = 0;
    cranksOnArm.angle = 0 deg - inputs.crankAngle;
    module Geometry.Joints.JointOrigin rightPedalSeat;   // the right pedal spindle, at the crank face
    rightPedalSeat.solid = cranksOnBracket.solid;
    rightPedalSeat.at = rightPedalEye.point;
    rightPedalSeat.name = "rightPedalEye";
    rightPedalSeat.nx = 0; rightPedalSeat.ny = 1; rightPedalSeat.nz = 0;
    module Geometry.Joints.RevoluteJoint rightPedalOnCrank;
    rightPedalOnCrank.solid = rightPedal.solid; rightPedalOnCrank.parent = rightPedalSeat.solid;
    rightPedalOnCrank.fromPoint = partOrigin.point;
    rightPedalOnCrank.fromNx = 0;
    rightPedalOnCrank.fromNy = 1;
    rightPedalOnCrank.fromNz = 0;
    rightPedalOnCrank.toPoint = rightPedalSeat.point;
    rightPedalOnCrank.toNx = 0;
    rightPedalOnCrank.toNy = 1;
    rightPedalOnCrank.toNz = 0;
    rightPedalOnCrank.angle = 0 deg;
    module Geometry.Joints.JointOrigin leftPedalSeat;   // the left pedal spindle, at the crank face
    leftPedalSeat.solid = cranksOnBracket.solid;
    leftPedalSeat.at = leftPedalEye.point;
    leftPedalSeat.name = "leftPedalEye";
    leftPedalSeat.nx = 0; leftPedalSeat.ny = 1; leftPedalSeat.nz = 0;
    module Geometry.Joints.RevoluteJoint leftPedalOnCrank;
    leftPedalOnCrank.solid = leftPedal.solid; leftPedalOnCrank.parent = leftPedalSeat.solid;
    leftPedalOnCrank.fromPoint = partOrigin.point;
    leftPedalOnCrank.fromNx = 0;
    leftPedalOnCrank.fromNy = 1;
    leftPedalOnCrank.fromNz = 0;
    leftPedalOnCrank.toPoint = leftPedalSeat.point;
    leftPedalOnCrank.toNx = 0;
    leftPedalOnCrank.toNy = 1;
    leftPedalOnCrank.toNz = 0;
    leftPedalOnCrank.angle = 0 deg;
    // ---- the outputs: the placed parts, gathered by sub-assembly
    let List<Solid> frameParts = [];
    append frameGround.solid to frameParts;
    for each piece in frameFittings.solids { append piece to frameParts; }
    let List<Solid> forkParts = [];
    append forkInHead.solid to forkParts;
    for each piece in forkOnSteerer.solids { append piece to forkParts; }
    let List<Solid> drivetrain = [];
    for each piece in drivetrainOnBracket.solids { append piece to drivetrain; }
    append cranksOnBracket.solid to drivetrain;
    for each piece in cranksOnArm.solids { append piece to drivetrain; }
    append rightPedalOnCrank.solid to drivetrain;
    append leftPedalOnCrank.solid to drivetrain;
    let List<Solid> brakes = [];
    for each piece in brakeFrontOnFork.solids { append piece to brakes; }
    for each piece in brakeRearOnDropout.solids { append piece to brakes; }
    for each piece in brakeHosesOnFrame.solids { append piece to brakes; }
    let List<Solid> accessories = [];
    for each piece in bottleAndGuardsOnFrame.solids { append piece to accessories; }
    for each piece in lightAndBellOnBar.solids { append piece to accessories; }
    for each piece in frontGuardOnFork.solids { append piece to accessories; }
    for each piece in cableHousingsOnFrame.solids { append piece to accessories; }
  }
}

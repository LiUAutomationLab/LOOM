MT RoadBike {
  // What this file is: an assembly others can use with their own sizes.
  descriptor { role Assembly; version "0.5"; usage Template; }

  // What the assembly is and what it is for, as the library shows it.
  about { summary "A disc-brake road bike as a manufacturable assembly of its real parts, each its own file in Parts/Made/ drawn at its own origin: a TIG-welded aluminium frame (coped tubes, welds, bosses, dropouts), a carbon fork in an integrated headset, a stem with its faceplate and screws, a drop bar with brake-shift levers and bar tape, two spoked wheels (hooked rim, hub, 24 J-bend spokes and nipples, six-bolt rotor, valve, and the 11-28 cassette at the rear) with their tyres and thru-axles, a bottom bracket, a compact 50/34 crankset (arms, spider, two rings and their bolts) with clipless pedals, a chain of individual links round the ring, the cog and the rear derailleur, a front derailleur, a seatpost with a two-bolt head, its clamp and a saddle on two rails, two brake calipers with their pads and pad pins, a bottle cage with its bottle on the down tube, a mini U-lock in its bracket on the seat-tube bosses, two mudguards, a front light and a bell on the handlebar, and a rear light on the seatpost. Bolted joints carry their screws in real holes; the brake hoses and gear cables run from the hoods' ports to the calipers' and derailleurs' ports. The wheels, steering, cranks and pedals turn on revolute joints and the seatpost slides, so Simulation > Motion can drive them. Metres; x rear to front, y to the drive side, z up, the ground at z = 0."; }

  // What comes out: each part, as the joints placed it.
  outputs {
    output List<Solid> frame source steps.frameOnAxle.solids;
    output List<Solid> headset source steps.headsetInHead.solids;
    output Solid fork source steps.forkInHead.solid;
    output List<Solid> stem source steps.stemOnSteerer.solids;
    output List<Solid> handlebar source steps.barSteered.solids;
    output List<Solid> barTape source steps.tapeSteered.solids;
    output List<Solid> rearWheel source steps.rearWheelOnAxle.solids;
    output Solid rearTyre source steps.rearTyreOnRim.solid;
    output Solid rearAxle source steps.rearAxleInDropouts.solid;
    output List<Solid> frontWheel source steps.frontWheelSteered.solids;
    output Solid frontTyre source steps.frontTyreSteered.solid;
    output Solid frontAxle source steps.frontAxleSteered.solid;
    output Solid bottomBracket source steps.bracketInShell.solid;
    output List<Solid> cranks source steps.cranksOnBracket.solids;
    output List<Solid> rightPedal source steps.rightPedalOnCrank.solids;
    output List<Solid> leftPedal source steps.leftPedalOnCrank.solids;
    output List<Solid> chain source steps.chainOnSprockets.solids;
    output Solid hanger source steps.hangerOnDropout.solid;
    output List<Solid> rearDerailleur source steps.rearDerailleurOnHanger.solids;
    output List<Solid> frontDerailleur source steps.frontDerailleurOnSeatTube.solids;
    output List<Solid> seatpost source steps.postInSeatTube.solids;
    output List<Solid> seatClamp source steps.clampOnSeatTube.solids;
    output List<Solid> saddle source steps.saddleOnPost.solids;
    output List<Solid> rearCaliper source steps.rearCaliperOnStay.solids;
    output List<Solid> frontCaliper source steps.frontCaliperSteered.solids;
    output Solid downTubeCage source steps.downCageOnBosses.solid;
    output List<Solid> downTubeBottle source steps.downBottleInCage.solids;
    output List<Solid> lock source steps.lockOnBosses.solids;
    output List<Solid> rearMudguard source steps.rearGuardOnEyelets.solids;
    output List<Solid> frontMudguard source steps.frontGuardSteered.solids;
    output List<Solid> frontLight source steps.frontLightSteered.solids;
    output List<Solid> bell source steps.bellSteered.solids;
    output List<Solid> rearLight source steps.rearLightOnPost.solids;
    output List<Solid> fasteners source steps.fasteners;
    output List<Solid> hosesAndCables source steps.lines;
  }

  // Changeable inputs: the frame's geometry, the fit, and the positions the joints can be driven through.
  parameters {
    parameter Length wheelRadius domain [0.3 m,0.37 m] default 0.34 m;
    parameter Length chainstay domain [0.38 m,0.46 m] default 0.41 m;
    parameter Length bbDrop domain [0.05 m,0.09 m] default 0.07 m;
    parameter Length seatLen domain [0.45 m,0.65 m] default 0.56 m;
    parameter Angle seatAngle domain [70 deg,76 deg] default 73.5 deg;
    parameter Length headTopX domain [0.7 m,0.9 m] default 0.795 m;
    parameter Length headTopZ domain [0.4 m,0.65 m] default 0.5275 m;
    parameter Angle headAngle domain [69 deg,75 deg] default 73 deg;
    parameter Length headLen domain [0.1 m,0.22 m] default 0.17 m;
    parameter Length axleToCrown domain [0.36 m,0.42 m] default 0.395 m;
    parameter Length rake domain [0.03 m,0.06 m] default 0.045 m;
    parameter Length crankLength domain [0.155 m,0.185 m] default 0.1725 m;
    parameter Integer bigRing domain [44,56] default 50;
    parameter Length stemReach domain [0.07 m,0.13 m] default 0.1 m;
    parameter Length spacers domain [0.005 m,0.04 m] default 0.02 m;
    parameter Length postExposed domain [0.08 m,0.3 m] default 0.16 m;
    parameter Angle steerAngle domain [-60 deg,60 deg] default 0 deg;
    parameter Angle crankAngle domain [-180 deg,180 deg] default -25 deg;
    parameter Angle rearWheelSpin domain [-360 deg,360 deg] default 0 deg;
    parameter Angle frontWheelSpin domain [-360 deg,360 deg] default 0 deg;
    parameter Length seatpostHeight domain [-0.06 m,0.06 m] default 0 m;
  }

  // Steps: bring in the parts, mark where they meet on the frame, join each one with the joint that lets it move as it does on a bike,
  // screw the bolted joints, then run the hoses and cables between the parts' ports.
  steps {
    // ---- where things are, in the bike: axles, bottom bracket, seat tube top, head tube ends, and the axes parts turn about
    let Length axleZ = inputs.wheelRadius;
    let Length bbx = inputs.chainstay;
    let Length bbz = axleZ - inputs.bbDrop;
    let Length stx = bbx - inputs.seatLen * cos(inputs.seatAngle);
    let Length stz = bbz + inputs.seatLen * sin(inputs.seatAngle);
    let Length htx = inputs.headTopX;
    let Length htz = axleZ + inputs.headTopZ;
    let Length hbx = htx + inputs.headLen * cos(inputs.headAngle);
    let Length hbz = htz - inputs.headLen * sin(inputs.headAngle);
    let Real steerX = 0 - cos(inputs.headAngle);
    let Real steerZ = sin(inputs.headAngle);
    let Real seatX = 0 - cos(inputs.seatAngle);
    let Real seatZ = sin(inputs.seatAngle);
    // the front axle hangs axleToCrown down the steering axis from the crown race, rake forward of it
    let Length fax = hbx + inputs.axleToCrown * cos(inputs.headAngle) + inputs.rake * sin(inputs.headAngle);
    let Length faz = hbz - inputs.axleToCrown * sin(inputs.headAngle) + inputs.rake * cos(inputs.headAngle);
    // the stem sits on the headset's 6 mm cover; the bar clamp is stem reach forward, square to the steerer
    let Length stemRise = 0.006 m;
    let Length barRise = stemRise + inputs.spacers + 0.02 m;
    let Length barx = htx + inputs.stemReach * sin(inputs.headAngle) + barRise * steerX;
    let Length barz = htz + inputs.stemReach * cos(inputs.headAngle) + barRise * steerZ;
    // the saddle rails sit level on the seatpost cradle, 24 mm above the post's exposed length (4.8 mm more for the cradle's lean)
    let Length railRise = inputs.postExposed + 0.024 m + inputs.seatpostHeight;
    // the down tube's direction (bottom bracket to 28 % up the head tube), and its top side square to it
    let Length dtx = hbx + (htx - hbx) * 0.28;
    let Length dtz = hbz + (htz - hbz) * 0.28;
    module Collections.Math.SquareRootReal downLength;
    downLength.value = ((dtx - bbx) / 1 m) * ((dtx - bbx) / 1 m) + ((dtz - bbz) / 1 m) * ((dtz - bbz) / 1 m);
    let Real tdx = ((dtx - bbx) / 1 m) / downLength.root;
    let Real tdz = ((dtz - bbz) / 1 m) / downLength.root;
    let Real ndx = 0 - tdz;
    let Real ndz = tdx;
    let Real fsx = sin(inputs.seatAngle);
    let Real fsz = cos(inputs.seatAngle);
    // the seatstays as Frame draws them (from the rear axle): from 15 % down the seat tube to their bend at 45 % of the seat tube top's
    // place; the seatstay bridge 45 % of the way between, the rear mudguard bolted to it along the radius from the axle
    let Length stayTopX = stx + (bbx - stx) * 0.15;
    let Length stayTopZ = stz - axleZ + (bbz - stz) * 0.15;
    let Length stayBendX = stx * 0.45;
    let Length stayBendZ = (stz - axleZ) * 0.45;
    let Length bridgeX = stayTopX + (stayBendX - stayTopX) * 0.45;
    let Length bridgeZ = stayTopZ + (stayBendZ - stayTopZ) * 0.45;
    let Angle bridgePhi = atan2(bridgeZ, bridgeX);
    // the guard's boss stands from its outside (12 mm clear of the tyre, 1.5 mm wall) to just under the 12 mm bridge rod (0.05 mm clear),
    // at least the 3 mm MudguardRear allows (a slack seat tube with long stays brings the bridge down onto the guard)
    let Length guardBossHeight = max(hypot(bridgeX, bridgeZ) - 0.006 m - (inputs.wheelRadius + 0.0135 m) - 0.00005 m, 0.003 m);
    // the fork's crown hole for the front mudguard (Fork drills it 0.3 mm ahead of and 32 mm under the crown race, in fork coordinates):
    // the guard's mount line runs from the front axle (rake ahead, axleToCrown down) through it
    let Length crownHoleX = 0.0003 m;
    let Length crownHoleZ = -0.032 m;
    let Angle crownLine = atan2(crownHoleZ + inputs.axleToCrown, crownHoleX - inputs.rake);

    // ---- parts, each from its own file in Parts/Made/
    module RoadBike.Parts.Made.Frame framePart;
    framePart.chainstay = inputs.chainstay; framePart.bbDrop = inputs.bbDrop;
    framePart.seatLen = inputs.seatLen; framePart.seatAngle = inputs.seatAngle;
    framePart.headTopX = inputs.headTopX; framePart.headTopZ = inputs.headTopZ;
    framePart.headAngle = inputs.headAngle; framePart.headLen = inputs.headLen;
    module RoadBike.Parts.Made.Headset headsetPart;
    headsetPart.headLen = inputs.headLen; headsetPart.spacers = inputs.spacers;
    module RoadBike.Parts.Made.Fork forkPart;
    forkPart.axleToCrown = inputs.axleToCrown; forkPart.rake = inputs.rake;
    forkPart.steererLength = inputs.headLen + stemRise + inputs.spacers + 0.038 m;
    module RoadBike.Parts.Made.Stem stemPart;
    stemPart.reach = inputs.stemReach; stemPart.spacers = inputs.spacers;
    module RoadBike.Parts.Made.Handlebar barPart;
    module RoadBike.Parts.Made.BarTape tapePart;
    module RoadBike.Parts.Made.Wheel rearWheelPart;
    rearWheelPart.radius = inputs.wheelRadius;
    rearWheelPart.hubWidth = 0.142 m; rearWheelPart.flangeLeft = -0.035 m; rearWheelPart.flangeRight = 0.022 m;
    rearWheelPart.rotorInset = 0.015 m; rearWheelPart.cogs = 10;
    module RoadBike.Parts.Made.Wheel frontWheelPart;
    // the front hub's left flange 22.5 mm out: its spokes (their J-bends reach 4.5 mm past the flange) then pass inside the caliper's
    // inner half as the wheel turns
    frontWheelPart.radius = inputs.wheelRadius; frontWheelPart.rotorInset = 0.0149 m; frontWheelPart.flangeLeft = -0.0225 m;
    module RoadBike.Parts.Made.Tyre tyrePart;
    tyrePart.radius = inputs.wheelRadius;
    module RoadBike.Parts.Made.ThruAxle rearAxlePart;
    rearAxlePart.length = 0.165 m;
    module RoadBike.Parts.Made.ThruAxle frontAxlePart;
    frontAxlePart.length = 0.123 m;
    module RoadBike.Parts.Made.BottomBracket bracketPart;
    module RoadBike.Parts.Made.Cranks cranksPart;
    cranksPart.crankLength = inputs.crankLength; cranksPart.bigRing = inputs.bigRing;
    module RoadBike.Parts.Made.Pedal pedalPart;
    module RoadBike.Parts.Made.Pedal leftPedalPart;
    leftPedalPart.hand = "left";
    // the chain round the big ring and the 19 tooth cog (the cassette's fourth, ChainLinks' default), sized from the frame
    module RoadBike.Parts.Made.ChainLinks chainPart;
    chainPart.chainstay = inputs.chainstay; chainPart.bbDrop = inputs.bbDrop; chainPart.ring = inputs.bigRing;
    module RoadBike.Parts.Made.DerailleurHanger hangerPart;
    module RoadBike.Parts.Made.RearDerailleur rearDerailleurPart;
    module RoadBike.Parts.Made.FrontDerailleur frontDerailleurPart;
    frontDerailleurPart.seatAngle = inputs.seatAngle; frontDerailleurPart.bigRing = inputs.bigRing;
    module RoadBike.Parts.Made.Seatpost postPart;
    postPart.exposed = inputs.postExposed; postPart.seatAngle = inputs.seatAngle;
    module RoadBike.Parts.Made.SeatClamp clampPart;
    module RoadBike.Parts.Made.Saddle saddlePart;
    module RoadBike.Parts.Made.BrakeCaliper rearCaliperPart;
    rearCaliperPart.footReach = 0 m;
    module RoadBike.Parts.Made.BrakeCaliper frontCaliperPart;
    frontCaliperPart.footReach = 0 m;
    module RoadBike.Parts.Made.BottleCage cagePart;
    module RoadBike.Parts.Made.Bottle bottlePart;
    module RoadBike.Parts.Made.ULock lockPart;
    module RoadBike.Parts.Made.MudguardRear rearGuardPart;
    rearGuardPart.tyreRadius = inputs.wheelRadius; rearGuardPart.mountPhi = bridgePhi; rearGuardPart.mountHeight = guardBossHeight;
    rearGuardPart.eyeletX = 0.052 m; rearGuardPart.eyeletZ = 0.058 m; rearGuardPart.eyeletY = 0.077 m;
    module RoadBike.Parts.Made.MudguardFront frontGuardPart;
    frontGuardPart.tyreRadius = inputs.wheelRadius; frontGuardPart.eyeletY = 0.056 m; frontGuardPart.mountHeight = 0.011 m;
    frontGuardPart.mountPhi = crownLine + 90 deg - inputs.headAngle;   // the crown line, turned from fork into bike coordinates

    module RoadBike.Parts.Made.FrontLight frontLightPart;
    frontLightPart.headAngle = inputs.headAngle;
    module RoadBike.Parts.Made.Bell bellPart;
    module RoadBike.Parts.Made.RearLight rearLightPart;
    rearLightPart.seatAngle = inputs.seatAngle;

    // ---- frames on the parts: every part is drawn on its own origin
    module Geometry.Points.PointXYZ partOrigin;
    partOrigin.x = 0 m; partOrigin.y = 0 m; partOrigin.z = 0 m;

    // ---- frames on the bike
    module Geometry.Points.PointXYZ rearAxle;
    rearAxle.x = 0 m; rearAxle.y = 0 m; rearAxle.z = axleZ;
    module Geometry.Points.PointXYZ frontAxle;
    frontAxle.x = fax; frontAxle.y = 0 m; frontAxle.z = faz;
    module Geometry.Points.PointXYZ bottomBracket;
    bottomBracket.x = bbx; bottomBracket.y = 0 m; bottomBracket.z = bbz;
    module Geometry.Points.PointXYZ headBottom;
    headBottom.x = hbx; headBottom.y = 0 m; headBottom.z = hbz;
    module Geometry.Points.PointXYZ stemBase;
    stemBase.x = htx + stemRise * steerX; stemBase.y = 0 m; stemBase.z = htz + stemRise * steerZ;
    module Geometry.Points.PointXYZ barClamp;
    barClamp.x = barx; barClamp.y = 0 m; barClamp.z = barz;
    // the light and the bell on the bar's 31.8 mm section, between the stem (20 mm out) and the bar tape (55 mm out): light right, bell left
    module Geometry.Points.PointXYZ lightOnBarAt;
    lightOnBarAt.x = barx; lightOnBarAt.y = 0.036 m; lightOnBarAt.z = barz;
    module Geometry.Points.PointXYZ bellOnBarAt;
    bellOnBarAt.x = barx; bellOnBarAt.y = -0.036 m; bellOnBarAt.z = barz;
    module Geometry.Points.PointXYZ seatTop;
    seatTop.x = stx; seatTop.y = 0 m; seatTop.z = stz;
    // the rear light just under the seatpost's head, so it clears the seat clamp with the post pushed down
    let Length lightRise = inputs.postExposed - 0.012 m + inputs.seatpostHeight;
    module Geometry.Points.PointXYZ rearLightAt;
    rearLightAt.x = stx + lightRise * seatX; rearLightAt.y = 0 m; rearLightAt.z = stz + lightRise * seatZ;
    module Geometry.Points.PointXYZ clampCentre;
    clampCentre.x = stx - 0.006 m * seatX; clampCentre.y = 0 m; clampCentre.z = stz - 0.006 m * seatZ;
    module Geometry.Points.PointXYZ railClamp;
    railClamp.x = stx + railRise * seatX; railClamp.y = 0 m; railClamp.z = stz + railRise * seatZ + 0.0048 m;
    module Geometry.Points.PointXYZ rightPedalEye;
    rightPedalEye.x = bbx + inputs.crankLength * cos(inputs.crankAngle); rightPedalEye.y = 0.075 m;
    rightPedalEye.z = bbz - inputs.crankLength * sin(inputs.crankAngle);
    module Geometry.Points.PointXYZ leftPedalEye;
    leftPedalEye.x = bbx - inputs.crankLength * cos(inputs.crankAngle); leftPedalEye.y = -0.075 m;
    leftPedalEye.z = bbz + inputs.crankLength * sin(inputs.crankAngle);
    module Geometry.Points.PointXYZ derailleurBolt;
    derailleurBolt.x = -0.012 m; derailleurBolt.y = 0.081 m; derailleurBolt.z = axleZ - 0.03 m;
    // calipers: on the rotors' braking band (70 mm out), post-mounted: the rear one on the left dropout plate, the front one on the fork's
    // mount plate behind the left blade (the front rotor sits 14.9 mm in, so the caliper's face meets the plate)
    module Geometry.Points.PointXYZ rearPads;
    rearPads.x = 0.07 m * cos(20 deg); rearPads.y = -0.0569 m; rearPads.z = axleZ + 0.07 m * sin(20 deg);
    module Geometry.Points.PointXYZ frontPads;
    frontPads.x = fax + 0.07 m * cos(144 deg); frontPads.y = -0.036 m; frontPads.z = faz + 0.07 m * sin(144 deg);
    // the bottle cage on the down-tube bosses (300 mm up), the lock bracket on the seat-tube bosses (205 mm up, above the front derailleur)
    module Geometry.Points.PointXYZ downCageSeat;
    downCageSeat.x = bbx + 0.3 m * tdx + 0.025 m * ndx; downCageSeat.y = 0 m; downCageSeat.z = bbz + 0.3 m * tdz + 0.025 m * ndz;
    module Geometry.Points.PointXYZ lockSeat;
    lockSeat.x = bbx + 0.2075 m * seatX + 0.0205 m * fsx; lockSeat.y = 0 m; lockSeat.z = bbz + 0.2075 m * seatZ + 0.0205 m * fsz;
    module Geometry.Points.PointXYZ downBottleBase;
    downBottleBase.x = bbx + 0.255 m * tdx + 0.0705 m * ndx; downBottleBase.y = 0 m; downBottleBase.z = bbz + 0.255 m * tdz + 0.0705 m * ndz;

    // ---- the frame stands on its rear axle; everything else hangs off it
    module Geometry.Joints.RigidJoint frameOnAxle;
    frameOnAxle.solids = framePart.solids;
    frameOnAxle.fromPoint = partOrigin.point; frameOnAxle.fromNx = 0; frameOnAxle.fromNy = 0; frameOnAxle.fromNz = 1;
    frameOnAxle.toPoint = rearAxle.point; frameOnAxle.toNx = 0; frameOnAxle.toNy = 0; frameOnAxle.toNz = 1;
    // the frame's members, picked out of the placed frame by the places Frame gives for them
    let Solid headTube = frameOnAxle.solids[framePart.headTubeIndex];
    let Solid seatTube = frameOnAxle.solids[framePart.seatTubeIndex];
    let Solid bbShell = frameOnAxle.solids[framePart.bbShellIndex];
    let Solid downTube = frameOnAxle.solids[framePart.downTubeIndex];
    let Solid leftDropout = frameOnAxle.solids[framePart.leftDropoutIndex];
    let Solid rightDropout = frameOnAxle.solids[framePart.rightDropoutIndex];
    let Solid seatstayBridge = frameOnAxle.solids[framePart.seatstayBridgeIndex];

    // ---- rear wheel and tyre spin on the thru-axle in the dropouts
    module Geometry.Joints.JointOrigin rearAxleInDropoutsSeat;   // the frame rightDropout gives this mate (moves with it)
    rearAxleInDropoutsSeat.solid = rightDropout; rearAxleInDropoutsSeat.at = rearAxle.point; rearAxleInDropoutsSeat.name = "rearAxle";
    rearAxleInDropoutsSeat.nx = 0; rearAxleInDropoutsSeat.ny = 1; rearAxleInDropoutsSeat.nz = 0;
    module Geometry.Joints.RigidJoint rearAxleInDropouts;
    rearAxleInDropouts.solid = rearAxlePart.solid; rearAxleInDropouts.parent = rearAxleInDropoutsSeat.solid;
    rearAxleInDropouts.fromPoint = partOrigin.point; rearAxleInDropouts.fromNx = 0; rearAxleInDropouts.fromNy = 1; rearAxleInDropouts.fromNz = 0;
    rearAxleInDropouts.toPoint = rearAxleInDropoutsSeat.point; rearAxleInDropouts.toNx = 0; rearAxleInDropouts.toNy = 1; rearAxleInDropouts.toNz = 0;
    module Geometry.Joints.JointOrigin rearWheelOnAxleSeat;   // the frame rearAxleInDropouts.solid gives this mate (moves with it)
    rearWheelOnAxleSeat.solid = rearAxleInDropouts.solid; rearWheelOnAxleSeat.at = rearAxle.point; rearWheelOnAxleSeat.name = "rearAxle";
    rearWheelOnAxleSeat.nx = 0; rearWheelOnAxleSeat.ny = 1; rearWheelOnAxleSeat.nz = 0;
    module Geometry.Joints.RevoluteJoint rearWheelOnAxle;
    rearWheelOnAxle.solids = rearWheelPart.solids; rearWheelOnAxle.parent = rearWheelOnAxleSeat.solid;
    rearWheelOnAxle.fromPoint = partOrigin.point; rearWheelOnAxle.fromNx = 0; rearWheelOnAxle.fromNy = 1; rearWheelOnAxle.fromNz = 0;
    rearWheelOnAxle.toPoint = rearWheelOnAxleSeat.point; rearWheelOnAxle.toNx = 0; rearWheelOnAxle.toNy = 1; rearWheelOnAxle.toNz = 0;
    rearWheelOnAxle.angle = inputs.rearWheelSpin;
    module Geometry.Joints.JointOrigin rearTyreOnRimSeat;   // the frame rearWheelOnAxle.solid gives this mate (moves with it)
    rearTyreOnRimSeat.solid = rearWheelOnAxle.solid; rearTyreOnRimSeat.at = rearAxle.point; rearTyreOnRimSeat.name = "rearAxle";
    rearTyreOnRimSeat.nx = 0; rearTyreOnRimSeat.ny = 1; rearTyreOnRimSeat.nz = 0;
    module Geometry.Joints.RevoluteJoint rearTyreOnRim;
    rearTyreOnRim.solid = tyrePart.solid; rearTyreOnRim.parent = rearTyreOnRimSeat.solid;
    rearTyreOnRim.fromPoint = partOrigin.point; rearTyreOnRim.fromNx = 0; rearTyreOnRim.fromNy = 1; rearTyreOnRim.fromNz = 0;
    rearTyreOnRim.toPoint = rearTyreOnRimSeat.point; rearTyreOnRim.toNx = 0; rearTyreOnRim.toNy = 1; rearTyreOnRim.toNz = 0;
    rearTyreOnRim.angle = inputs.rearWheelSpin;

    // ---- steering: the headset sits in the head tube; the fork and the stem turn in it about the steering axis
    module Geometry.Joints.JointOrigin headsetInHeadSeat;   // the frame headTube gives this mate (moves with it)
    headsetInHeadSeat.solid = headTube; headsetInHeadSeat.at = headBottom.point; headsetInHeadSeat.name = "headBottom";
    headsetInHeadSeat.nx = steerX; headsetInHeadSeat.ny = 0; headsetInHeadSeat.nz = steerZ;
    module Geometry.Joints.RigidJoint headsetInHead;
    headsetInHead.solids = headsetPart.solids; headsetInHead.parent = headsetInHeadSeat.solid;
    headsetInHead.fromPoint = partOrigin.point; headsetInHead.fromNx = 0; headsetInHead.fromNy = 0; headsetInHead.fromNz = 1;
    headsetInHead.toPoint = headsetInHeadSeat.point; headsetInHead.toNx = steerX; headsetInHead.toNy = 0; headsetInHead.toNz = steerZ;
    // the fork's own screws, seated in its holes before it is placed (fork coordinates), so they turn with it: the front mudguard's
    // bolt into the crown (along the guard's mount line, crownLine) and an M5 through each stay's tab into the dropout eyelets
    let Length forkAxleZ = 0 m - inputs.axleToCrown;
    module Geometry.Points.PointXYZ crownHoleWall;
    crownHoleWall.x = crownHoleX + 0.006 m * cos(crownLine); crownHoleWall.y = 0.0021 m; crownHoleWall.z = crownHoleZ + 0.006 m * sin(crownLine);
    module Geometry.Points.PointXYZ guardUnderCrown;
    guardUnderCrown.x = crownHoleX - 0.014 m * cos(crownLine); guardUnderCrown.y = 0 m; guardUnderCrown.z = crownHoleZ - 0.014 m * sin(crownLine);
    module Geometry.Hardware.FastenerInHole crownScrew;
    crownScrew.solid = forkPart.solid; crownScrew.at = [crownHoleWall.point]; crownScrew.opening = guardUnderCrown.point;
    // the head on the front guard's boss, 13.7 mm out of the crown
    crownScrew.size = "M5"; crownScrew.length = 0.02 m; crownScrew.standOff = 0.0137 m; crownScrew.material = "Stainless Steel 304"; crownScrew.torque = "4 Nm";
    module Geometry.Operations.SetProperty crownScrewName;
    crownScrewName.solid = crownScrew.solid; crownScrewName.name = "Name"; crownScrewName.value = "Mudguard crown screw M5x20";
    let List<Solid> forkWithScrews = [forkPart.solid, crownScrewName.solid];
    let List<Length> mountHoleX = [-0.0344 m, -0.0535 m];   // 144 deg round from forward: clear of the blade
    let List<Length> mountHoleZ = [0.0656 m, 0.0511 m];
    for each k in range(2) {
      module Geometry.Points.PointXYZ mountWall;
      mountWall.x = inputs.rake + mountHoleX[k] + 0.00275 m; mountWall.y = -0.053 m; mountWall.z = forkAxleZ + mountHoleZ[k];
      module Geometry.Points.PointXYZ mountFace;
      mountFace.x = inputs.rake + mountHoleX[k]; mountFace.y = -0.056 m; mountFace.z = forkAxleZ + mountHoleZ[k];
      module Geometry.Hardware.FastenerInHole frontCaliperScrew;
      frontCaliperScrew.solid = forkPart.solid; frontCaliperScrew.at = [mountWall.point]; frontCaliperScrew.opening = mountFace.point;
      frontCaliperScrew.size = "M5"; frontCaliperScrew.length = 0.014 m; frontCaliperScrew.torque = "6 Nm";
      module Geometry.Operations.SetProperty frontCaliperScrewName;
      frontCaliperScrewName.solid = frontCaliperScrew.solid; frontCaliperScrewName.name = "Name"; frontCaliperScrewName.value = "Caliper mount screw M5x14";
      append frontCaliperScrewName.solid to forkWithScrews;
    }
    for each k in range(2) {
      module Geometry.Points.PointXYZ forkEyeletWall;
      forkEyeletWall.x = inputs.rake + 0.008 m + 0.00275 m; forkEyeletWall.y = (if k == 0 then -0.053 m else 0.053 m); forkEyeletWall.z = forkAxleZ - 0.015 m;
      module Geometry.Points.PointXYZ forkTabFace;
      forkTabFace.x = inputs.rake + 0.008 m; forkTabFace.y = (if k == 0 then -0.058 m else 0.058 m); forkTabFace.z = forkAxleZ - 0.015 m;
      module Geometry.Hardware.FastenerInHole forkEyeletScrew;
      forkEyeletScrew.solid = forkPart.solid; forkEyeletScrew.at = [forkEyeletWall.point]; forkEyeletScrew.opening = forkTabFace.point;
      forkEyeletScrew.size = "M5"; forkEyeletScrew.length = 0.01 m; forkEyeletScrew.standOff = 0.002 m; forkEyeletScrew.material = "Stainless Steel 304"; forkEyeletScrew.torque = "4 Nm";
      module Geometry.Operations.SetProperty forkEyeletScrewName;
      forkEyeletScrewName.solid = forkEyeletScrew.solid; forkEyeletScrewName.name = "Name"; forkEyeletScrewName.value = "Mudguard eyelet screw M5x10";
      append forkEyeletScrewName.solid to forkWithScrews;
    }
    module Geometry.Joints.JointOrigin forkInHeadSeat;   // the frame headTube gives this mate (moves with it)
    forkInHeadSeat.solid = headTube; forkInHeadSeat.at = headBottom.point; forkInHeadSeat.name = "headBottom";
    forkInHeadSeat.nx = steerX; forkInHeadSeat.ny = 0; forkInHeadSeat.nz = steerZ;
    module Geometry.Joints.RevoluteJoint forkInHead;
    forkInHead.solids = forkWithScrews; forkInHead.parent = forkInHeadSeat.solid;
    forkInHead.fromPoint = partOrigin.point; forkInHead.fromNx = 0; forkInHead.fromNy = 0; forkInHead.fromNz = 1;
    forkInHead.toPoint = forkInHeadSeat.point; forkInHead.toNx = steerX; forkInHead.toNy = 0; forkInHead.toNz = steerZ;
    forkInHead.angle = inputs.steerAngle;
    module Geometry.Joints.JointOrigin stemOnSteererSeat;   // the frame forkInHead.solid gives this mate (moves with it)
    stemOnSteererSeat.solid = forkInHead.solid; stemOnSteererSeat.at = stemBase.point; stemOnSteererSeat.name = "stemBase";
    stemOnSteererSeat.nx = steerX; stemOnSteererSeat.ny = 0; stemOnSteererSeat.nz = steerZ;
    module Geometry.Joints.RevoluteJoint stemOnSteerer;
    stemOnSteerer.solids = stemPart.solids; stemOnSteerer.parent = stemOnSteererSeat.solid;
    stemOnSteerer.fromPoint = partOrigin.point; stemOnSteerer.fromNx = 0; stemOnSteerer.fromNy = 0; stemOnSteerer.fromNz = 1;
    stemOnSteerer.toPoint = stemOnSteererSeat.point; stemOnSteerer.toNx = steerX; stemOnSteerer.toNy = 0; stemOnSteerer.toNz = steerZ;
    stemOnSteerer.angle = inputs.steerAngle;

    // ---- the bar and its tape, the front wheel, tyre, axle, caliper and mudguard are placed where they sit with the bars straight,
    //      then turned about the steering axis with the fork (a joint's frame is in the bike, not on its parent: finding F3)
    module Geometry.Joints.JointOrigin barInStemSeat;   // the frame stemOnSteerer.solid gives this mate (moves with it)
    barInStemSeat.solid = stemOnSteerer.solid; barInStemSeat.at = barClamp.point; barInStemSeat.name = "barClamp";
    barInStemSeat.nx = steerX; barInStemSeat.ny = 0; barInStemSeat.nz = steerZ;
    module Geometry.Joints.RigidJoint barInStem;
    barInStem.solids = barPart.solids; barInStem.parent = barInStemSeat.solid;
    barInStem.fromPoint = partOrigin.point; barInStem.fromNx = 0; barInStem.fromNy = 0; barInStem.fromNz = 1;
    barInStem.toPoint = barInStemSeat.point; barInStem.toNx = steerX; barInStem.toNy = 0; barInStem.toNz = steerZ;
    module Geometry.Joints.JointOrigin barSteeredSeat;   // the frame stemOnSteerer.solid gives this mate (moves with it)
    barSteeredSeat.solid = stemOnSteerer.solid; barSteeredSeat.at = headBottom.point; barSteeredSeat.name = "headBottom";
    barSteeredSeat.nx = steerX; barSteeredSeat.ny = 0; barSteeredSeat.nz = steerZ;
    module Geometry.Joints.RevoluteJoint barSteered;
    barSteered.solids = barInStem.solids; barSteered.parent = barSteeredSeat.solid;
    barSteered.fromPoint = headBottom.point; barSteered.fromNx = steerX; barSteered.fromNy = 0; barSteered.fromNz = steerZ;
    barSteered.toPoint = barSteeredSeat.point; barSteered.toNx = steerX; barSteered.toNy = 0; barSteered.toNz = steerZ;
    barSteered.angle = inputs.steerAngle;
    module Geometry.Joints.JointOrigin tapeOnBarSeat;   // the frame barInStem.solid gives this mate (moves with it)
    tapeOnBarSeat.solid = barInStem.solid; tapeOnBarSeat.at = barClamp.point; tapeOnBarSeat.name = "barClamp";
    tapeOnBarSeat.nx = steerX; tapeOnBarSeat.ny = 0; tapeOnBarSeat.nz = steerZ;
    module Geometry.Joints.RigidJoint tapeOnBar;
    tapeOnBar.solids = tapePart.solids; tapeOnBar.parent = tapeOnBarSeat.solid;
    tapeOnBar.fromPoint = partOrigin.point; tapeOnBar.fromNx = 0; tapeOnBar.fromNy = 0; tapeOnBar.fromNz = 1;
    tapeOnBar.toPoint = tapeOnBarSeat.point; tapeOnBar.toNx = steerX; tapeOnBar.toNy = 0; tapeOnBar.toNz = steerZ;
    module Geometry.Joints.JointOrigin tapeSteeredSeat;   // the frame barSteered.solid gives this mate (moves with it)
    tapeSteeredSeat.solid = barSteered.solid; tapeSteeredSeat.at = headBottom.point; tapeSteeredSeat.name = "headBottom";
    tapeSteeredSeat.nx = steerX; tapeSteeredSeat.ny = 0; tapeSteeredSeat.nz = steerZ;
    module Geometry.Joints.RevoluteJoint tapeSteered;
    tapeSteered.solids = tapeOnBar.solids; tapeSteered.parent = tapeSteeredSeat.solid;
    tapeSteered.fromPoint = headBottom.point; tapeSteered.fromNx = steerX; tapeSteered.fromNy = 0; tapeSteered.fromNz = steerZ;
    tapeSteered.toPoint = tapeSteeredSeat.point; tapeSteered.toNx = steerX; tapeSteered.toNy = 0; tapeSteered.toNz = steerZ;
    tapeSteered.angle = inputs.steerAngle;
    // the front light and the bell on the bar, turned with it like the tape
    module Geometry.Joints.JointOrigin frontLightOnBarSeat;   // the frame barInStem.solid gives this mate (moves with it)
    frontLightOnBarSeat.solid = barInStem.solid; frontLightOnBarSeat.at = lightOnBarAt.point; frontLightOnBarSeat.name = "lightOnBarAt";
    frontLightOnBarSeat.nx = steerX; frontLightOnBarSeat.ny = 0; frontLightOnBarSeat.nz = steerZ;
    module Geometry.Joints.RigidJoint frontLightOnBar;
    frontLightOnBar.solids = frontLightPart.solids; frontLightOnBar.parent = frontLightOnBarSeat.solid;
    frontLightOnBar.fromPoint = partOrigin.point; frontLightOnBar.fromNx = 0; frontLightOnBar.fromNy = 0; frontLightOnBar.fromNz = 1;
    frontLightOnBar.toPoint = frontLightOnBarSeat.point; frontLightOnBar.toNx = steerX; frontLightOnBar.toNy = 0; frontLightOnBar.toNz = steerZ;
    module Geometry.Joints.JointOrigin frontLightSteeredSeat;   // the frame barSteered.solid gives this mate (moves with it)
    frontLightSteeredSeat.solid = barSteered.solid; frontLightSteeredSeat.at = headBottom.point; frontLightSteeredSeat.name = "headBottom";
    frontLightSteeredSeat.nx = steerX; frontLightSteeredSeat.ny = 0; frontLightSteeredSeat.nz = steerZ;
    module Geometry.Joints.RevoluteJoint frontLightSteered;
    frontLightSteered.solids = frontLightOnBar.solids; frontLightSteered.parent = frontLightSteeredSeat.solid;
    frontLightSteered.fromPoint = headBottom.point; frontLightSteered.fromNx = steerX; frontLightSteered.fromNy = 0; frontLightSteered.fromNz = steerZ;
    frontLightSteered.toPoint = frontLightSteeredSeat.point; frontLightSteered.toNx = steerX; frontLightSteered.toNy = 0; frontLightSteered.toNz = steerZ;
    frontLightSteered.angle = inputs.steerAngle;
    module Geometry.Joints.JointOrigin bellOnBarSeat;   // the frame barInStem.solid gives this mate (moves with it)
    bellOnBarSeat.solid = barInStem.solid; bellOnBarSeat.at = bellOnBarAt.point; bellOnBarSeat.name = "bellOnBarAt";
    bellOnBarSeat.nx = steerX; bellOnBarSeat.ny = 0; bellOnBarSeat.nz = steerZ;
    module Geometry.Joints.RigidJoint bellOnBar;
    bellOnBar.solids = bellPart.solids; bellOnBar.parent = bellOnBarSeat.solid;
    bellOnBar.fromPoint = partOrigin.point; bellOnBar.fromNx = 0; bellOnBar.fromNy = 0; bellOnBar.fromNz = 1;
    bellOnBar.toPoint = bellOnBarSeat.point; bellOnBar.toNx = steerX; bellOnBar.toNy = 0; bellOnBar.toNz = steerZ;
    module Geometry.Joints.JointOrigin bellSteeredSeat;   // the frame barSteered.solid gives this mate (moves with it)
    bellSteeredSeat.solid = barSteered.solid; bellSteeredSeat.at = headBottom.point; bellSteeredSeat.name = "headBottom";
    bellSteeredSeat.nx = steerX; bellSteeredSeat.ny = 0; bellSteeredSeat.nz = steerZ;
    module Geometry.Joints.RevoluteJoint bellSteered;
    bellSteered.solids = bellOnBar.solids; bellSteered.parent = bellSteeredSeat.solid;
    bellSteered.fromPoint = headBottom.point; bellSteered.fromNx = steerX; bellSteered.fromNy = 0; bellSteered.fromNz = steerZ;
    bellSteered.toPoint = bellSteeredSeat.point; bellSteered.toNx = steerX; bellSteered.toNy = 0; bellSteered.toNz = steerZ;
    bellSteered.angle = inputs.steerAngle;

    module Geometry.Joints.JointOrigin frontAxleInForkSeat;   // the frame forkInHead.solid gives this mate (moves with it)
    frontAxleInForkSeat.solid = forkInHead.solid; frontAxleInForkSeat.at = frontAxle.point; frontAxleInForkSeat.name = "frontAxle";
    frontAxleInForkSeat.nx = 0; frontAxleInForkSeat.ny = 1; frontAxleInForkSeat.nz = 0;
    module Geometry.Joints.RigidJoint frontAxleInFork;
    frontAxleInFork.solid = frontAxlePart.solid; frontAxleInFork.parent = frontAxleInForkSeat.solid;
    frontAxleInFork.fromPoint = partOrigin.point; frontAxleInFork.fromNx = 0; frontAxleInFork.fromNy = 1; frontAxleInFork.fromNz = 0;
    frontAxleInFork.toPoint = frontAxleInForkSeat.point; frontAxleInFork.toNx = 0; frontAxleInFork.toNy = 1; frontAxleInFork.toNz = 0;
    module Geometry.Joints.JointOrigin frontAxleSteeredSeat;   // the frame forkInHead.solid gives this mate (moves with it)
    frontAxleSteeredSeat.solid = forkInHead.solid; frontAxleSteeredSeat.at = headBottom.point; frontAxleSteeredSeat.name = "headBottom";
    frontAxleSteeredSeat.nx = steerX; frontAxleSteeredSeat.ny = 0; frontAxleSteeredSeat.nz = steerZ;
    module Geometry.Joints.RevoluteJoint frontAxleSteered;
    frontAxleSteered.solid = frontAxleInFork.solid; frontAxleSteered.parent = frontAxleSteeredSeat.solid;
    frontAxleSteered.fromPoint = headBottom.point; frontAxleSteered.fromNx = steerX; frontAxleSteered.fromNy = 0; frontAxleSteered.fromNz = steerZ;
    frontAxleSteered.toPoint = frontAxleSteeredSeat.point; frontAxleSteered.toNx = steerX; frontAxleSteered.toNy = 0; frontAxleSteered.toNz = steerZ;
    frontAxleSteered.angle = inputs.steerAngle;
    module Geometry.Joints.JointOrigin frontWheelOnAxleSeat;   // the frame frontAxleInFork.solid gives this mate (moves with it)
    frontWheelOnAxleSeat.solid = frontAxleInFork.solid; frontWheelOnAxleSeat.at = frontAxle.point; frontWheelOnAxleSeat.name = "frontAxle";
    frontWheelOnAxleSeat.nx = 0; frontWheelOnAxleSeat.ny = 1; frontWheelOnAxleSeat.nz = 0;
    module Geometry.Joints.RevoluteJoint frontWheelOnAxle;
    frontWheelOnAxle.solids = frontWheelPart.solids; frontWheelOnAxle.parent = frontWheelOnAxleSeat.solid;
    frontWheelOnAxle.fromPoint = partOrigin.point; frontWheelOnAxle.fromNx = 0; frontWheelOnAxle.fromNy = 1; frontWheelOnAxle.fromNz = 0;
    frontWheelOnAxle.toPoint = frontWheelOnAxleSeat.point; frontWheelOnAxle.toNx = 0; frontWheelOnAxle.toNy = 1; frontWheelOnAxle.toNz = 0;
    frontWheelOnAxle.angle = inputs.frontWheelSpin;
    module Geometry.Joints.JointOrigin frontWheelSteeredSeat;   // the frame forkInHead.solid gives this mate (moves with it)
    frontWheelSteeredSeat.solid = forkInHead.solid; frontWheelSteeredSeat.at = headBottom.point; frontWheelSteeredSeat.name = "headBottom";
    frontWheelSteeredSeat.nx = steerX; frontWheelSteeredSeat.ny = 0; frontWheelSteeredSeat.nz = steerZ;
    module Geometry.Joints.RevoluteJoint frontWheelSteered;
    frontWheelSteered.solids = frontWheelOnAxle.solids; frontWheelSteered.parent = frontWheelSteeredSeat.solid;
    frontWheelSteered.fromPoint = headBottom.point; frontWheelSteered.fromNx = steerX; frontWheelSteered.fromNy = 0; frontWheelSteered.fromNz = steerZ;
    frontWheelSteered.toPoint = frontWheelSteeredSeat.point; frontWheelSteered.toNx = steerX; frontWheelSteered.toNy = 0; frontWheelSteered.toNz = steerZ;
    frontWheelSteered.angle = inputs.steerAngle;
    module Geometry.Joints.JointOrigin frontTyreOnRimSeat;   // the frame frontWheelOnAxle.solid gives this mate (moves with it)
    frontTyreOnRimSeat.solid = frontWheelOnAxle.solid; frontTyreOnRimSeat.at = frontAxle.point; frontTyreOnRimSeat.name = "frontAxle";
    frontTyreOnRimSeat.nx = 0; frontTyreOnRimSeat.ny = 1; frontTyreOnRimSeat.nz = 0;
    module Geometry.Joints.RevoluteJoint frontTyreOnRim;
    frontTyreOnRim.solid = tyrePart.solid; frontTyreOnRim.parent = frontTyreOnRimSeat.solid;
    frontTyreOnRim.fromPoint = partOrigin.point; frontTyreOnRim.fromNx = 0; frontTyreOnRim.fromNy = 1; frontTyreOnRim.fromNz = 0;
    frontTyreOnRim.toPoint = frontTyreOnRimSeat.point; frontTyreOnRim.toNx = 0; frontTyreOnRim.toNy = 1; frontTyreOnRim.toNz = 0;
    frontTyreOnRim.angle = inputs.frontWheelSpin;
    module Geometry.Joints.JointOrigin frontTyreSteeredSeat;   // the frame forkInHead.solid gives this mate (moves with it)
    frontTyreSteeredSeat.solid = forkInHead.solid; frontTyreSteeredSeat.at = headBottom.point; frontTyreSteeredSeat.name = "headBottom";
    frontTyreSteeredSeat.nx = steerX; frontTyreSteeredSeat.ny = 0; frontTyreSteeredSeat.nz = steerZ;
    module Geometry.Joints.RevoluteJoint frontTyreSteered;
    frontTyreSteered.solid = frontTyreOnRim.solid; frontTyreSteered.parent = frontTyreSteeredSeat.solid;
    frontTyreSteered.fromPoint = headBottom.point; frontTyreSteered.fromNx = steerX; frontTyreSteered.fromNy = 0; frontTyreSteered.fromNz = steerZ;
    frontTyreSteered.toPoint = frontTyreSteeredSeat.point; frontTyreSteered.toNx = steerX; frontTyreSteered.toNy = 0; frontTyreSteered.toNz = steerZ;
    frontTyreSteered.angle = inputs.steerAngle;

    module Geometry.Joints.JointOrigin frontCaliperOnForkSeat;   // the frame forkInHead.solid gives this mate (moves with it)
    frontCaliperOnForkSeat.solid = forkInHead.solid; frontCaliperOnForkSeat.at = frontPads.point; frontCaliperOnForkSeat.name = "frontPads";
    frontCaliperOnForkSeat.nx = cos(144 deg); frontCaliperOnForkSeat.ny = 0; frontCaliperOnForkSeat.nz = sin(144 deg);
    module Geometry.Joints.RigidJoint frontCaliperOnFork;
    frontCaliperOnFork.solids = frontCaliperPart.solids; frontCaliperOnFork.parent = frontCaliperOnForkSeat.solid;
    frontCaliperOnFork.fromPoint = partOrigin.point; frontCaliperOnFork.fromNx = 0; frontCaliperOnFork.fromNy = 0; frontCaliperOnFork.fromNz = 1;
    frontCaliperOnFork.toPoint = frontCaliperOnForkSeat.point;
    frontCaliperOnFork.toNx = cos(144 deg); frontCaliperOnFork.toNy = 0; frontCaliperOnFork.toNz = sin(144 deg);
    module Geometry.Joints.JointOrigin frontCaliperSteeredSeat;   // the frame forkInHead.solid gives this mate (moves with it)
    frontCaliperSteeredSeat.solid = forkInHead.solid; frontCaliperSteeredSeat.at = headBottom.point; frontCaliperSteeredSeat.name = "headBottom";
    frontCaliperSteeredSeat.nx = steerX; frontCaliperSteeredSeat.ny = 0; frontCaliperSteeredSeat.nz = steerZ;
    module Geometry.Joints.RevoluteJoint frontCaliperSteered;
    frontCaliperSteered.solids = frontCaliperOnFork.solids; frontCaliperSteered.parent = frontCaliperSteeredSeat.solid;
    frontCaliperSteered.fromPoint = headBottom.point; frontCaliperSteered.fromNx = steerX; frontCaliperSteered.fromNy = 0; frontCaliperSteered.fromNz = steerZ;
    frontCaliperSteered.toPoint = frontCaliperSteeredSeat.point; frontCaliperSteered.toNx = steerX; frontCaliperSteered.toNy = 0; frontCaliperSteered.toNz = steerZ;
    frontCaliperSteered.angle = inputs.steerAngle;

    module Geometry.Joints.JointOrigin frontGuardOnForkSeat;   // the frame forkInHead.solid gives this mate (moves with it)
    frontGuardOnForkSeat.solid = forkInHead.solid; frontGuardOnForkSeat.at = frontAxle.point; frontGuardOnForkSeat.name = "frontAxle";
    frontGuardOnForkSeat.nx = 0; frontGuardOnForkSeat.ny = 0; frontGuardOnForkSeat.nz = 1;
    module Geometry.Joints.RigidJoint frontGuardOnFork;
    frontGuardOnFork.solids = frontGuardPart.solids; frontGuardOnFork.parent = frontGuardOnForkSeat.solid;
    frontGuardOnFork.fromPoint = partOrigin.point; frontGuardOnFork.fromNx = 0; frontGuardOnFork.fromNy = 0; frontGuardOnFork.fromNz = 1;
    frontGuardOnFork.toPoint = frontGuardOnForkSeat.point; frontGuardOnFork.toNx = 0; frontGuardOnFork.toNy = 0; frontGuardOnFork.toNz = 1;
    module Geometry.Joints.JointOrigin frontGuardSteeredSeat;   // the frame forkInHead.solid gives this mate (moves with it)
    frontGuardSteeredSeat.solid = forkInHead.solid; frontGuardSteeredSeat.at = headBottom.point; frontGuardSteeredSeat.name = "headBottom";
    frontGuardSteeredSeat.nx = steerX; frontGuardSteeredSeat.ny = 0; frontGuardSteeredSeat.nz = steerZ;
    module Geometry.Joints.RevoluteJoint frontGuardSteered;
    frontGuardSteered.solids = frontGuardOnFork.solids; frontGuardSteered.parent = frontGuardSteeredSeat.solid;
    frontGuardSteered.fromPoint = headBottom.point; frontGuardSteered.fromNx = steerX; frontGuardSteered.fromNy = 0; frontGuardSteered.fromNz = steerZ;
    frontGuardSteered.toPoint = frontGuardSteeredSeat.point; frontGuardSteered.toNx = steerX; frontGuardSteered.toNy = 0; frontGuardSteered.toNz = steerZ;
    frontGuardSteered.angle = inputs.steerAngle;

    // ---- drivetrain: the bottom bracket in the shell, the cranks turning in it, a pedal on each crank eye, the derailleurs, the chain
    module Geometry.Joints.JointOrigin bracketInShellSeat;   // the frame bbShell gives this mate (moves with it)
    bracketInShellSeat.solid = bbShell; bracketInShellSeat.at = bottomBracket.point; bracketInShellSeat.name = "bottomBracket";
    bracketInShellSeat.nx = 0; bracketInShellSeat.ny = 1; bracketInShellSeat.nz = 0;
    module Geometry.Joints.RigidJoint bracketInShell;
    bracketInShell.solid = bracketPart.solid; bracketInShell.parent = bracketInShellSeat.solid;
    bracketInShell.fromPoint = partOrigin.point; bracketInShell.fromNx = 0; bracketInShell.fromNy = 1; bracketInShell.fromNz = 0;
    bracketInShell.toPoint = bracketInShellSeat.point; bracketInShell.toNx = 0; bracketInShell.toNy = 1; bracketInShell.toNz = 0;
    module Geometry.Joints.JointOrigin cranksOnBracketSeat;   // the frame bracketInShell.solid gives this mate (moves with it)
    cranksOnBracketSeat.solid = bracketInShell.solid; cranksOnBracketSeat.at = bottomBracket.point; cranksOnBracketSeat.name = "bottomBracket";
    cranksOnBracketSeat.nx = 0; cranksOnBracketSeat.ny = 1; cranksOnBracketSeat.nz = 0;
    module Geometry.Joints.RevoluteJoint cranksOnBracket;
    cranksOnBracket.solids = cranksPart.solids; cranksOnBracket.parent = cranksOnBracketSeat.solid;
    cranksOnBracket.fromPoint = partOrigin.point; cranksOnBracket.fromNx = 0; cranksOnBracket.fromNy = 1; cranksOnBracket.fromNz = 0;
    cranksOnBracket.toPoint = cranksOnBracketSeat.point; cranksOnBracket.toNx = 0; cranksOnBracket.toNy = 1; cranksOnBracket.toNz = 0;
    cranksOnBracket.angle = inputs.crankAngle;
    // the pedals stay level: each spins on its own axle, at the crank eye the crank angle puts it at
    module Geometry.Joints.JointOrigin rightPedalOnCrankSeat;   // the frame cranksOnBracket.solid gives this mate (moves with it)
    rightPedalOnCrankSeat.solid = cranksOnBracket.solid; rightPedalOnCrankSeat.at = rightPedalEye.point; rightPedalOnCrankSeat.name = "rightPedalEye";
    rightPedalOnCrankSeat.nx = 0; rightPedalOnCrankSeat.ny = 1; rightPedalOnCrankSeat.nz = 0;
    module Geometry.Joints.RevoluteJoint rightPedalOnCrank;
    rightPedalOnCrank.solids = pedalPart.solids; rightPedalOnCrank.parent = rightPedalOnCrankSeat.solid;
    rightPedalOnCrank.fromPoint = partOrigin.point; rightPedalOnCrank.fromNx = 0; rightPedalOnCrank.fromNy = 1; rightPedalOnCrank.fromNz = 0;
    rightPedalOnCrank.toPoint = rightPedalOnCrankSeat.point; rightPedalOnCrank.toNx = 0; rightPedalOnCrank.toNy = 1; rightPedalOnCrank.toNz = 0;
    rightPedalOnCrank.angle = 0 deg;
    module Geometry.Joints.JointOrigin leftPedalOnCrankSeat;   // the frame cranksOnBracket.solid gives this mate (moves with it)
    leftPedalOnCrankSeat.solid = cranksOnBracket.solid; leftPedalOnCrankSeat.at = leftPedalEye.point; leftPedalOnCrankSeat.name = "leftPedalEye";
    leftPedalOnCrankSeat.nx = 0; leftPedalOnCrankSeat.ny = 1; leftPedalOnCrankSeat.nz = 0;
    module Geometry.Joints.RevoluteJoint leftPedalOnCrank;
    leftPedalOnCrank.solids = leftPedalPart.solids; leftPedalOnCrank.parent = leftPedalOnCrankSeat.solid;
    leftPedalOnCrank.fromPoint = partOrigin.point; leftPedalOnCrank.fromNx = 0; leftPedalOnCrank.fromNy = 1; leftPedalOnCrank.fromNz = 0;
    leftPedalOnCrank.toPoint = leftPedalOnCrankSeat.point; leftPedalOnCrank.toNx = 0; leftPedalOnCrank.toNy = 1; leftPedalOnCrank.toNz = 0;
    leftPedalOnCrank.angle = 0 deg;
    module Geometry.Joints.JointOrigin hangerOnDropoutSeat;   // the frame rightDropout gives this mate (moves with it)
    hangerOnDropoutSeat.solid = rightDropout; hangerOnDropoutSeat.at = rearAxle.point; hangerOnDropoutSeat.name = "rearAxle";
    hangerOnDropoutSeat.nx = 0; hangerOnDropoutSeat.ny = 0; hangerOnDropoutSeat.nz = 1;
    module Geometry.Joints.RigidJoint hangerOnDropout;
    hangerOnDropout.solid = hangerPart.solid; hangerOnDropout.parent = hangerOnDropoutSeat.solid;
    hangerOnDropout.fromPoint = partOrigin.point; hangerOnDropout.fromNx = 0; hangerOnDropout.fromNy = 0; hangerOnDropout.fromNz = 1;
    hangerOnDropout.toPoint = hangerOnDropoutSeat.point; hangerOnDropout.toNx = 0; hangerOnDropout.toNy = 0; hangerOnDropout.toNz = 1;
    module Geometry.Joints.JointOrigin rearDerailleurOnHangerSeat;   // the frame hangerOnDropout.solid gives this mate (moves with it)
    rearDerailleurOnHangerSeat.solid = hangerOnDropout.solid; rearDerailleurOnHangerSeat.at = derailleurBolt.point; rearDerailleurOnHangerSeat.name = "derailleurBolt";
    rearDerailleurOnHangerSeat.nx = 0; rearDerailleurOnHangerSeat.ny = 0; rearDerailleurOnHangerSeat.nz = 1;
    module Geometry.Joints.RigidJoint rearDerailleurOnHanger;
    rearDerailleurOnHanger.solids = rearDerailleurPart.solids; rearDerailleurOnHanger.parent = rearDerailleurOnHangerSeat.solid;
    rearDerailleurOnHanger.fromPoint = partOrigin.point; rearDerailleurOnHanger.fromNx = 0; rearDerailleurOnHanger.fromNy = 0; rearDerailleurOnHanger.fromNz = 1;
    rearDerailleurOnHanger.toPoint = rearDerailleurOnHangerSeat.point; rearDerailleurOnHanger.toNx = 0; rearDerailleurOnHanger.toNy = 0; rearDerailleurOnHanger.toNz = 1;
    module Geometry.Joints.JointOrigin frontDerailleurOnSeatTubeSeat;   // the frame seatTube gives this mate (moves with it)
    frontDerailleurOnSeatTubeSeat.solid = seatTube; frontDerailleurOnSeatTubeSeat.at = bottomBracket.point; frontDerailleurOnSeatTubeSeat.name = "bottomBracket";
    frontDerailleurOnSeatTubeSeat.nx = 0; frontDerailleurOnSeatTubeSeat.ny = 0; frontDerailleurOnSeatTubeSeat.nz = 1;
    module Geometry.Joints.RigidJoint frontDerailleurOnSeatTube;
    frontDerailleurOnSeatTube.solids = frontDerailleurPart.solids; frontDerailleurOnSeatTube.parent = frontDerailleurOnSeatTubeSeat.solid;
    frontDerailleurOnSeatTube.fromPoint = partOrigin.point; frontDerailleurOnSeatTube.fromNx = 0; frontDerailleurOnSeatTube.fromNy = 0; frontDerailleurOnSeatTube.fromNz = 1;
    frontDerailleurOnSeatTube.toPoint = frontDerailleurOnSeatTubeSeat.point; frontDerailleurOnSeatTube.toNx = 0; frontDerailleurOnSeatTube.toNy = 0; frontDerailleurOnSeatTube.toNz = 1;
    module Geometry.Joints.JointOrigin chainOnSprocketsSeat;   // the frame frameOnAxle.solid gives this mate (moves with it)
    chainOnSprocketsSeat.solid = frameOnAxle.solid; chainOnSprocketsSeat.at = rearAxle.point; chainOnSprocketsSeat.name = "rearAxle";
    chainOnSprocketsSeat.nx = 0; chainOnSprocketsSeat.ny = 0; chainOnSprocketsSeat.nz = 1;
    module Geometry.Joints.RigidJoint chainOnSprockets;
    chainOnSprockets.solids = chainPart.solids; chainOnSprockets.parent = chainOnSprocketsSeat.solid;
    chainOnSprockets.fromPoint = partOrigin.point; chainOnSprockets.fromNx = 0; chainOnSprockets.fromNy = 0; chainOnSprockets.fromNz = 1;
    chainOnSprockets.toPoint = chainOnSprocketsSeat.point; chainOnSprockets.toNx = 0; chainOnSprockets.toNy = 0; chainOnSprockets.toNz = 1;

    // ---- seat: the post slides in the seat tube; the clamp closes the tube's top on it; the saddle sits level on its cradle
    module Geometry.Joints.JointOrigin postInSeatTubeSeat;   // the frame seatTube gives this mate (moves with it)
    postInSeatTubeSeat.solid = seatTube; postInSeatTubeSeat.at = seatTop.point; postInSeatTubeSeat.name = "seatTop";
    postInSeatTubeSeat.nx = seatX; postInSeatTubeSeat.ny = 0; postInSeatTubeSeat.nz = seatZ;
    module Geometry.Joints.SliderJoint postInSeatTube;
    postInSeatTube.solids = postPart.solids; postInSeatTube.parent = postInSeatTubeSeat.solid;
    postInSeatTube.fromPoint = partOrigin.point; postInSeatTube.fromNx = 0; postInSeatTube.fromNy = 0; postInSeatTube.fromNz = 1;
    postInSeatTube.toPoint = postInSeatTubeSeat.point; postInSeatTube.toNx = seatX; postInSeatTube.toNy = 0; postInSeatTube.toNz = seatZ;
    postInSeatTube.offset = inputs.seatpostHeight;
    module Geometry.Joints.JointOrigin clampOnSeatTubeSeat;   // the frame seatTube gives this mate (moves with it)
    clampOnSeatTubeSeat.solid = seatTube; clampOnSeatTubeSeat.at = clampCentre.point; clampOnSeatTubeSeat.name = "clampCentre";
    clampOnSeatTubeSeat.nx = seatX; clampOnSeatTubeSeat.ny = 0; clampOnSeatTubeSeat.nz = seatZ;
    module Geometry.Joints.RigidJoint clampOnSeatTube;
    clampOnSeatTube.solids = clampPart.solids; clampOnSeatTube.parent = clampOnSeatTubeSeat.solid;
    clampOnSeatTube.fromPoint = partOrigin.point; clampOnSeatTube.fromNx = 0; clampOnSeatTube.fromNy = 0; clampOnSeatTube.fromNz = 1;
    clampOnSeatTube.toPoint = clampOnSeatTubeSeat.point; clampOnSeatTube.toNx = seatX; clampOnSeatTube.toNy = 0; clampOnSeatTube.toNz = seatZ;
    module Geometry.Joints.JointOrigin saddleOnPostSeat;   // the frame postInSeatTube.solid gives this mate (moves with it)
    saddleOnPostSeat.solid = postInSeatTube.solid; saddleOnPostSeat.at = railClamp.point; saddleOnPostSeat.name = "railClamp";
    saddleOnPostSeat.nx = 0; saddleOnPostSeat.ny = 0; saddleOnPostSeat.nz = 1;
    module Geometry.Joints.RigidJoint saddleOnPost;
    saddleOnPost.solids = saddlePart.solids; saddleOnPost.parent = saddleOnPostSeat.solid;
    saddleOnPost.fromPoint = partOrigin.point; saddleOnPost.fromNx = 0; saddleOnPost.fromNy = 0; saddleOnPost.fromNz = 1;
    saddleOnPost.toPoint = saddleOnPostSeat.point; saddleOnPost.toNx = 0; saddleOnPost.toNy = 0; saddleOnPost.toNz = 1;

    // the rear light on the post: it slides with it
    module Geometry.Joints.JointOrigin rearLightOnPostSeat;   // the frame postInSeatTube.solid gives this mate (moves with it)
    rearLightOnPostSeat.solid = postInSeatTube.solid; rearLightOnPostSeat.at = rearLightAt.point; rearLightOnPostSeat.name = "rearLightAt";
    rearLightOnPostSeat.nx = seatX; rearLightOnPostSeat.ny = 0; rearLightOnPostSeat.nz = seatZ;
    module Geometry.Joints.RigidJoint rearLightOnPost;
    rearLightOnPost.solids = rearLightPart.solids; rearLightOnPost.parent = rearLightOnPostSeat.solid;
    rearLightOnPost.fromPoint = partOrigin.point; rearLightOnPost.fromNx = 0; rearLightOnPost.fromNy = 0; rearLightOnPost.fromNz = 1;
    rearLightOnPost.toPoint = rearLightOnPostSeat.point; rearLightOnPost.toNx = seatX; rearLightOnPost.toNy = 0; rearLightOnPost.toNz = seatZ;

    // ---- rear brake: a post-mount caliper over the rear rotor, 20 deg up, its outboard face on the left dropout plate's inner face
    module Geometry.Joints.JointOrigin rearCaliperOnStaySeat;   // the frame leftDropout gives this mate (moves with it)
    rearCaliperOnStaySeat.solid = leftDropout; rearCaliperOnStaySeat.at = rearPads.point; rearCaliperOnStaySeat.name = "rearPads";
    rearCaliperOnStaySeat.nx = cos(20 deg); rearCaliperOnStaySeat.ny = 0; rearCaliperOnStaySeat.nz = sin(20 deg);
    module Geometry.Joints.RigidJoint rearCaliperOnStay;
    rearCaliperOnStay.solids = rearCaliperPart.solids; rearCaliperOnStay.parent = rearCaliperOnStaySeat.solid;
    rearCaliperOnStay.fromPoint = partOrigin.point; rearCaliperOnStay.fromNx = 0; rearCaliperOnStay.fromNy = 0; rearCaliperOnStay.fromNz = 1;
    rearCaliperOnStay.toPoint = rearCaliperOnStaySeat.point;
    rearCaliperOnStay.toNx = cos(20 deg); rearCaliperOnStay.toNy = 0; rearCaliperOnStay.toNz = sin(20 deg);

    // ---- bottle cages on their bosses, bottles in the cages, the rear mudguard on the dropout eyelets
    module Geometry.Joints.JointOrigin downCageOnBossesSeat;   // the frame downTube gives this mate (moves with it)
    downCageOnBossesSeat.solid = downTube; downCageOnBossesSeat.at = downCageSeat.point; downCageOnBossesSeat.name = "downCageSeat";
    downCageOnBossesSeat.nx = ndx; downCageOnBossesSeat.ny = 0; downCageOnBossesSeat.nz = ndz;
    module Geometry.Joints.RigidJoint downCageOnBosses;
    downCageOnBosses.solid = cagePart.solid; downCageOnBosses.parent = downCageOnBossesSeat.solid;
    downCageOnBosses.fromPoint = partOrigin.point; downCageOnBosses.fromNx = 0; downCageOnBosses.fromNy = 0; downCageOnBosses.fromNz = 1;
    downCageOnBosses.toPoint = downCageOnBossesSeat.point; downCageOnBosses.toNx = ndx; downCageOnBosses.toNy = 0; downCageOnBosses.toNz = ndz;
    module Geometry.Joints.JointOrigin lockOnBossesSeat;   // the frame seatTube gives this mate (moves with it)
    lockOnBossesSeat.solid = seatTube; lockOnBossesSeat.at = lockSeat.point; lockOnBossesSeat.name = "lockSeat";
    lockOnBossesSeat.nx = fsx; lockOnBossesSeat.ny = 0; lockOnBossesSeat.nz = fsz;
    module Geometry.Joints.RigidJoint lockOnBosses;
    lockOnBosses.solids = lockPart.solids; lockOnBosses.parent = lockOnBossesSeat.solid;
    lockOnBosses.fromPoint = partOrigin.point; lockOnBosses.fromNx = 0; lockOnBosses.fromNy = 0; lockOnBosses.fromNz = 1;
    lockOnBosses.toPoint = lockOnBossesSeat.point; lockOnBosses.toNx = fsx; lockOnBosses.toNy = 0; lockOnBosses.toNz = fsz;
    lockOnBosses.angle = 180 deg;
    module Geometry.Joints.JointOrigin downBottleInCageSeat;   // the frame downCageOnBosses.solid gives this mate (moves with it)
    downBottleInCageSeat.solid = downCageOnBosses.solid; downBottleInCageSeat.at = downBottleBase.point; downBottleInCageSeat.name = "downBottleBase";
    downBottleInCageSeat.nx = tdx; downBottleInCageSeat.ny = 0; downBottleInCageSeat.nz = tdz;
    module Geometry.Joints.RigidJoint downBottleInCage;
    downBottleInCage.solids = bottlePart.solids; downBottleInCage.parent = downBottleInCageSeat.solid;
    downBottleInCage.fromPoint = partOrigin.point; downBottleInCage.fromNx = 0; downBottleInCage.fromNy = 0; downBottleInCage.fromNz = 1;
    downBottleInCage.toPoint = downBottleInCageSeat.point; downBottleInCage.toNx = tdx; downBottleInCage.toNy = 0; downBottleInCage.toNz = tdz;
    module Geometry.Joints.JointOrigin rearGuardOnEyeletsSeat;   // the frame leftDropout gives this mate (moves with it)
    rearGuardOnEyeletsSeat.solid = leftDropout; rearGuardOnEyeletsSeat.at = rearAxle.point; rearGuardOnEyeletsSeat.name = "rearAxle";
    rearGuardOnEyeletsSeat.nx = 0; rearGuardOnEyeletsSeat.ny = 0; rearGuardOnEyeletsSeat.nz = 1;
    module Geometry.Joints.RigidJoint rearGuardOnEyelets;
    rearGuardOnEyelets.solids = rearGuardPart.solids; rearGuardOnEyelets.parent = rearGuardOnEyeletsSeat.solid;
    rearGuardOnEyelets.fromPoint = partOrigin.point; rearGuardOnEyelets.fromNx = 0; rearGuardOnEyelets.fromNy = 0; rearGuardOnEyelets.fromNz = 1;
    rearGuardOnEyelets.toPoint = rearGuardOnEyeletsSeat.point; rearGuardOnEyelets.toNx = 0; rearGuardOnEyelets.toNy = 0; rearGuardOnEyelets.toNz = 1;

    // ---- bolted joints: each screw seated in its hole on the posed part, its head on the part it holds
    let List<Solid> fasteners = [forkInHead.solids[1], forkInHead.solids[2], forkInHead.solids[3], forkInHead.solids[4], forkInHead.solids[5]];
    // bottle cage and lock bracket screws: M5 x 12 into the bosses, heads on the 3 mm straps
    let List<Length> bossAlong = [0.3 m, 0.364 m, 0.2075 m, 0.2715 m];
    let List<Real> bossDx = [tdx, tdx, seatX, seatX];
    let List<Real> bossDz = [tdz, tdz, seatZ, seatZ];
    let List<Real> bossNx = [ndx, ndx, fsx, fsx];
    let List<Real> bossNz = [ndz, ndz, fsz, fsz];
    let List<Length> bossReach = [0.025 m, 0.025 m, 0.0205 m, 0.0205 m];
    for each k in range(4) {
      module Geometry.Points.PointXYZ holeWall;
      holeWall.x = bbx + bossAlong[k] * bossDx[k] + (bossReach[k] - 0.002 m) * bossNx[k]; holeWall.y = 0.0021 m;
      holeWall.z = bbz + bossAlong[k] * bossDz[k] + (bossReach[k] - 0.002 m) * bossNz[k];
      module Geometry.Points.PointXYZ strapTop;
      strapTop.x = bbx + bossAlong[k] * bossDx[k] + (bossReach[k] + 0.003 m) * bossNx[k]; strapTop.y = 0 m;
      strapTop.z = bbz + bossAlong[k] * bossDz[k] + (bossReach[k] + 0.003 m) * bossNz[k];
      module Geometry.Hardware.FastenerInHole cageScrew;
      cageScrew.solid = frameOnAxle.solids[framePart.firstBottleBossIndex + k]; cageScrew.at = [holeWall.point]; cageScrew.opening = strapTop.point;
      // the head on the 3 mm strap
      cageScrew.size = "M5"; cageScrew.length = 0.012 m; cageScrew.standOff = 0.003 m; cageScrew.material = "Stainless Steel 304"; cageScrew.torque = "3 Nm";
      module Geometry.Operations.SetProperty cageScrewName;
      cageScrewName.solid = cageScrew.solid; cageScrewName.name = "Name"; cageScrewName.value = if k < 2 then "Bottle cage screw M5x12" else "Lock bracket screw M5x12";
      append cageScrewName.solid to fasteners;
    }
    // derailleur hanger screws: M4 x 10 through the hanger into the right dropout
    let List<Length> hangerX = [0.018 m, 0.016 m];
    let List<Length> hangerZ = [-0.004 m, 0.007 m];
    for each k in range(2) {
      module Geometry.Points.PointXYZ hangerWall;
      hangerWall.x = hangerX[k] + 0.00165 m; hangerWall.y = 0.074 m; hangerWall.z = axleZ + hangerZ[k];
      module Geometry.Points.PointXYZ hangerFace;
      hangerFace.x = hangerX[k]; hangerFace.y = 0.081 m; hangerFace.z = axleZ + hangerZ[k];
      module Geometry.Hardware.FastenerInHole hangerScrew;
      hangerScrew.solid = rightDropout; hangerScrew.at = [hangerWall.point]; hangerScrew.opening = hangerFace.point;
      // the head on the 4 mm hanger
      hangerScrew.size = "M4"; hangerScrew.length = 0.01 m; hangerScrew.standOff = 0.004 m; hangerScrew.torque = "2 Nm";
      module Geometry.Operations.SetProperty hangerScrewName;
      hangerScrewName.solid = hangerScrew.solid; hangerScrewName.name = "Name"; hangerScrewName.value = "Hanger screw M4x10";
      append hangerScrewName.solid to fasteners;
    }
    // rear mudguard: an M5 x 10 through each stay's eyelet tab into the dropout's eyelet
    let List<Real> sides = [-1, 1];
    for each k in range(2) {
      module Geometry.Points.PointXYZ eyeletWall;
      eyeletWall.x = 0.052 m + 0.00275 m; eyeletWall.y = sides[k] * 0.074 m; eyeletWall.z = axleZ + 0.058 m;
      module Geometry.Points.PointXYZ tabFace;
      tabFace.x = 0.052 m; tabFace.y = sides[k] * 0.079 m; tabFace.z = axleZ + 0.058 m;
      module Geometry.Hardware.FastenerInHole eyeletScrew;
      eyeletScrew.solid = if k == 0 then leftDropout else rightDropout; eyeletScrew.at = [eyeletWall.point]; eyeletScrew.opening = tabFace.point;
      // the head on the 2 mm stay
      eyeletScrew.size = "M5"; eyeletScrew.length = 0.01 m; eyeletScrew.standOff = 0.002 m; eyeletScrew.material = "Stainless Steel 304"; eyeletScrew.torque = "4 Nm";
      module Geometry.Operations.SetProperty eyeletScrewName;
      eyeletScrewName.solid = eyeletScrew.solid; eyeletScrewName.name = "Name"; eyeletScrewName.value = "Mudguard eyelet screw M5x10";
      append eyeletScrewName.solid to fasteners;
    }

    // rear caliper: two M5 x 14 from outside the left dropout plate into the caliper's post-mount threads
    let List<Length> brakeHoleX = [0.0727 m, 0.0645 m];   // 20 deg round from forward: at 22 its top corner touched the seatstay's weld
    let List<Length> brakeHoleZ = [0.0137 m, 0.0362 m];
    for each k in range(2) {
      module Geometry.Points.PointXYZ caliperThread;
      caliperThread.x = brakeHoleX[k] + 0.0021 m; caliperThread.y = -0.066 m; caliperThread.z = axleZ + brakeHoleZ[k];
      module Geometry.Points.PointXYZ plateOutside;
      plateOutside.x = brakeHoleX[k]; plateOutside.y = -0.077 m; plateOutside.z = axleZ + brakeHoleZ[k];
      module Geometry.Hardware.FastenerInHole caliperScrew;
      caliperScrew.solid = rearCaliperOnStay.solid; caliperScrew.at = [caliperThread.point]; caliperScrew.opening = plateOutside.point;
      // the head on the 6 mm plate (its face is 6.1 mm out)
      caliperScrew.size = "M5"; caliperScrew.length = 0.014 m; caliperScrew.standOff = 0.0062 m; caliperScrew.torque = "6 Nm";
      module Geometry.Operations.SetProperty caliperScrewName;
      caliperScrewName.solid = caliperScrew.solid; caliperScrewName.name = "Name"; caliperScrewName.value = "Caliper mount screw M5x14";
      append caliperScrewName.solid to fasteners;
    }
    // rear mudguard to the seatstay bridge: an M5 x 16 up through the guard's boss into the bridge (radial at bridgePhi, from the guard's
    // inside, 12 mm clear of the tyre, to the bridge's centre)
    module Geometry.Points.PointXYZ bridgeHoleWall;
    bridgeHoleWall.x = bridgeX; bridgeHoleWall.y = 0.00275 m; bridgeHoleWall.z = axleZ + bridgeZ;
    module Geometry.Points.PointXYZ guardInside;
    guardInside.x = (inputs.wheelRadius + 0.012 m) * cos(bridgePhi); guardInside.y = 0 m; guardInside.z = axleZ + (inputs.wheelRadius + 0.012 m) * sin(bridgePhi);
    module Geometry.Hardware.FastenerInHole guardBolt;
    guardBolt.solid = seatstayBridge; guardBolt.at = [bridgeHoleWall.point]; guardBolt.opening = guardInside.point;
    // through the guard and its boss (1.8 mm more than the boss's height)
    guardBolt.size = "M5"; guardBolt.length = 0.016 m; guardBolt.standOff = guardBossHeight + 0.0018 m; guardBolt.material = "Stainless Steel 304"; guardBolt.torque = "4 Nm";
    module Geometry.Operations.SetProperty guardBoltName;
    guardBoltName.solid = guardBolt.solid; guardBoltName.name = "Name"; guardBoltName.value = "Mudguard bridge screw M5x16";
    append guardBoltName.solid to fasteners;

    // ---- hoses and cables: from the hoods' ports to the calipers' and derailleurs' ports, along the frame
    module Geometry.Pipes.PortIn leftLever;
    leftLever.solid = barSteered.solid; leftLever.name = "brake L";
    module Geometry.Pipes.PortIn rightLever;
    rightLever.solid = barSteered.solid; rightLever.name = "brake R";
    module Geometry.Pipes.PortIn leftShifter;
    leftShifter.solid = barSteered.solid; leftShifter.name = "shift L";
    module Geometry.Pipes.PortIn rightShifter;
    rightShifter.solid = barSteered.solid; rightShifter.name = "shift R";
    module Geometry.Pipes.PortIn frontCaliperPort;
    frontCaliperPort.solid = frontCaliperSteered.solid; frontCaliperPort.name = "hose";
    module Geometry.Pipes.PortIn rearCaliperPort;
    rearCaliperPort.solid = rearCaliperOnStay.solid; rearCaliperPort.name = "hose";
    module Geometry.Pipes.PortIn rearDerailleurPort;
    rearDerailleurPort.solid = rearDerailleurOnHanger.solids[0]; rearDerailleurPort.name = "cable";
    module Geometry.Pipes.PortIn frontDerailleurPort;
    frontDerailleurPort.solid = frontDerailleurOnSeatTube.solids[0]; frontDerailleurPort.name = "cable";
    // the route points: in front of the head tube (the front hose, which turns with the bars), along the down tube's underside (the front
    // gear cable), under the top tube and down the seatstays (the rear lines, fixed to the frame: static bend radius)
    // the rear lines loop in front of the head tube first, as on most bikes: that slack lets the bars turn without the lines doubling back.
    // The rear hose crosses to the left in front of the gear cable (its loop 55 mm further forward), so the two never touch as the bars turn.
    module Geometry.Points.PointXYZ hoseLoop;
    hoseLoop.x = hbx + 0.12 m; hoseLoop.y = -0.02 m; hoseLoop.z = hbz + 0.12 m;
    module Geometry.Points.PointXYZ shiftLoop;
    shiftLoop.x = hbx + 0.065 m; shiftLoop.y = 0.05 m; shiftLoop.z = hbz + 0.13 m;
    module Geometry.Points.PointXYZ headRight;
    headRight.x = hbx + 0.03 m; headRight.y = 0.045 m; headRight.z = hbz + 0.09 m;
    module Geometry.Points.PointXYZ headLeft;
    headLeft.x = hbx + 0.03 m; headLeft.y = -0.045 m; headLeft.z = hbz + 0.09 m;
    // the rear lines run under the top tube, each on its own side and wide of the seat-tube bottle's cap, round behind the seat tube
    // under the top tube's joint (clear of the bottle in front of it), then down the outside of its seatstay (past the bridge, then the
    // stay's bend): the hose to the caliper on the
    // left, the gear cable to the derailleur on the right (round the shell, the cable tool's bend radius cut the corner through the cranks)
    let Length ttx = bbx + (stx - bbx) * 0.93;
    let Length ttz = bbz + (stz - bbz) * 0.93;
    let Length tfx = hbx + (htx - hbx) * 0.72;
    let Length tfz = hbz + (htz - hbz) * 0.72;
    let List<Real> lineSides = [-1, 1];
    let List<Point> underTopFront = [];
    let List<Point> underTopRear = [];
    let List<Point> seatCluster = [];
    let List<Point> stayUpper = [];
    let List<Point> stayLower = [];
    for each k in range(2) {
      module Geometry.Points.PointXYZ topFront;
      topFront.x = tfx + (ttx - tfx) * 0.25; topFront.y = lineSides[k] * 0.01 m; topFront.z = tfz + (ttz - tfz) * 0.25 - 0.024 m;
      module Geometry.Points.PointXYZ topRear;
      topRear.x = tfx + (ttx - tfx) * 0.88; topRear.y = lineSides[k] * 0.028 m; topRear.z = tfz + (ttz - tfz) * 0.88 - 0.024 m;
      module Geometry.Points.PointXYZ cluster;
      cluster.x = bbx + 0.47 m * seatX - 0.03 m * fsx; cluster.y = lineSides[k] * 0.03 m; cluster.z = bbz + 0.47 m * seatZ - 0.03 m * fsz;
      module Geometry.Points.PointXYZ upperStay;
      upperStay.x = bridgeX - 0.002 m; upperStay.y = lineSides[k] * 0.046 m; upperStay.z = axleZ + bridgeZ + 0.003 m;
      module Geometry.Points.PointXYZ lowerStay;
      lowerStay.x = stayBendX + 0.007 m; lowerStay.y = lineSides[k] * 0.072 m; lowerStay.z = axleZ + stayBendZ - 0.01 m;
      append topFront.point to underTopFront;
      append topRear.point to underTopRear;
      append cluster.point to seatCluster;
      append upperStay.point to stayUpper;
      append lowerStay.point to stayLower;
    }
    module Geometry.Points.PointXYZ dtUpperF;
    dtUpperF.x = bbx + 0.5 m * tdx; dtUpperF.y = -0.027 m; dtUpperF.z = bbz + 0.5 m * tdz;
    // the front gear cable runs down the left side of the down tube (27 mm out; its radius is 21 mm), rising to the tube's top side near
    // the shell, so it comes up into the space in front of the seat tube without crossing the down tube or the shell to reach the derailleur
    module Geometry.Points.PointXYZ dtLowerF;
    dtLowerF.x = bbx + 0.11 m * tdx + 0.012 m * ndx; dtLowerF.y = -0.027 m; dtLowerF.z = bbz + 0.11 m * tdz + 0.012 m * ndz;

    module Geometry.Cables.SplineCable frontHose;
    // the front hose runs from the bars to the fork, both turning with the steering: its route points turn with them, round the steering
    // axis through the head tube's bottom (Rodrigues: v cos + (k x v) sin + k (k . v)(1 - cos), k = the axis)
    // in front of the head tube, the left of the crown, half way down the left blade
    let List<Length> hoseX = [hbx + 0.06 m, hbx + 0.05 m, (hbx + fax) * 0.5 - 0.005 m];
    let List<Length> hoseY = [0 m, -0.07 m, -0.08 m];
    let List<Length> hoseZ = [hbz + 0.05 m, hbz - 0.03 m, (hbz + faz) * 0.5 + 0.02 m];
    let List<Point> steeredRoute = [];
    for each k in range(3) {
      let Length vx = hoseX[k] - hbx;
      let Length vy = hoseY[k];
      let Length vz = hoseZ[k] - hbz;
      let Length along = steerX * vx + steerZ * vz;
      module Geometry.Points.PointXYZ steered;
      steered.x = hbx + vx * cos(inputs.steerAngle) - steerZ * vy * sin(inputs.steerAngle) + steerX * along * (1 - cos(inputs.steerAngle));
      steered.y = vy * cos(inputs.steerAngle) + (steerZ * vx - steerX * vz) * sin(inputs.steerAngle);
      steered.z = hbz + vz * cos(inputs.steerAngle) + steerX * vy * sin(inputs.steerAngle) + steerZ * along * (1 - cos(inputs.steerAngle));
      append steered.point to steeredRoute;
    }
    frontHose.startPort = leftLever.port; frontHose.endPort = frontCaliperPort.port; frontHose.via = steeredRoute;
    frontHose.cableType = "hydraulic hose 5"; frontHose.motion = "dynamic"; frontHose.label = "Front brake hose";
    module Geometry.Cables.SplineCable rearHose;
    rearHose.startPort = rightLever.port; rearHose.endPort = rearCaliperPort.port;
    rearHose.via = [hoseLoop.point, headLeft.point, underTopFront[0], underTopRear[0], seatCluster[0], stayUpper[0], stayLower[0]];
    rearHose.cableType = "hydraulic hose 5"; rearHose.motion = "static"; rearHose.label = "Rear brake hose";
    module Geometry.Cables.SplineCable rearShiftCable;
    rearShiftCable.startPort = rightShifter.port; rearShiftCable.endPort = rearDerailleurPort.port;
    rearShiftCable.via = [shiftLoop.point, headRight.point, underTopFront[1], underTopRear[1], seatCluster[1], stayUpper[1], stayLower[1]];
    rearShiftCable.cableType = "shift housing 4"; rearShiftCable.motion = "static"; rearShiftCable.label = "Rear gear cable";
    module Geometry.Cables.SplineCable frontShiftCable;
    frontShiftCable.startPort = leftShifter.port; frontShiftCable.endPort = frontDerailleurPort.port;
    frontShiftCable.via = [dtUpperF.point, dtLowerF.point];
    frontShiftCable.cableType = "shift housing 4"; frontShiftCable.motion = "static"; frontShiftCable.label = "Front gear cable";
    let List<Solid> lines = [frontHose.solid, rearHose.solid, rearShiftCable.solid, frontShiftCable.solid];
  }
}

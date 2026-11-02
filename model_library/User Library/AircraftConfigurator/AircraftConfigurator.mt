MT AircraftConfigurator {
  descriptor { version "0.2"; usage Instance; }
  naturalLanguage { summary "A whole aircraft from the workshop configurators, on aircraft axes: x aft from the nose tip, y to the right wing, z up (the axes of the wing, tail and nacelle classes, as in CPACS). The nose, barrel and aft fuselage are built along +x (direction -1); two wings sit on the barrel at height wingZ; the vertical tail stands on the tail cone; the horizontal tail is either on the cone (conventional) or on top of the fin (tTail); two engine pods hang under the wings or sit on the aft fuselage (aftEngines). Each group has a details switch, because the whole aircraft in full detail needs more evaluation steps than one evaluation allows. Version 0.2: with blendedWingBody true, a BWBConfigurator body replaces the nose, barrel and aft section; the outer wings start at the body's wing root, two fins stand on the body near its trailing edge, there is no tailplane, and the two engines stand on pylons on top of the aft body. BWBSection gives the body height under the fins and pylons."; }
  methodSignature {
    value Length radius source configuration.radius;
    value Length noseLength source configuration.noseLength;
    value Length noseCabinLength source configuration.noseCabinLength;
    value Real noseBluntness source configuration.noseBluntness;
    value Length noseDroop source configuration.noseDroop;
    value Length barrelLength source configuration.barrelLength;
    value Length aftCabinLength source configuration.aftCabinLength;
    value Length coneLength source configuration.coneLength;
    value Length tailEndRadius source configuration.tailEndRadius;
    value Length upsweep source configuration.upsweep;
    value Length framePitch source configuration.framePitch;
    value Integer stringerCount source configuration.stringerCount;
    value Boolean fuselageDetails source configuration.fuselageDetails;
    value Length wingX source configuration.wingX;
    value Length wingZ source configuration.wingZ;
    value Length semiSpan source configuration.semiSpan;
    value Length wingRootChord source configuration.wingRootChord;
    value Length wingTipChord source configuration.wingTipChord;
    value Length wingSweep source configuration.wingSweep;
    value Length wingTipRise source configuration.wingTipRise;
    value Angle wingTipTwist source configuration.wingTipTwist;
    value Real wingThickness source configuration.wingThickness;
    value Length wingRibSpacing source configuration.wingRibSpacing;
    value Boolean wingDetails source configuration.wingDetails;
    value Length finX source configuration.finX;
    value Length finHeight source configuration.finHeight;
    value Length finRootChord source configuration.finRootChord;
    value Length finTipChord source configuration.finTipChord;
    value Length finSweep source configuration.finSweep;
    value Boolean tTail source configuration.tTail;
    value Length tailplaneX source configuration.tailplaneX;
    value Length tailplaneSemiSpan source configuration.tailplaneSemiSpan;
    value Length tailplaneRootChord source configuration.tailplaneRootChord;
    value Length tailplaneTipChord source configuration.tailplaneTipChord;
    value Length tailplaneSweep source configuration.tailplaneSweep;
    value Angle tailplaneDihedral source configuration.tailplaneDihedral;
    value Length tailRibSpacing source configuration.tailRibSpacing;
    value Boolean tailDetails source configuration.tailDetails;
    value Boolean aftEngines source configuration.aftEngines;
    value Length nacelleLength source configuration.nacelleLength;
    value Length nacelleRadius source configuration.nacelleRadius;
    value Length engineY source configuration.engineY;
    value Length engineDrop source configuration.engineDrop;
    value Length aftEngineX source configuration.aftEngineX;
    value Length podDistance source configuration.podDistance;
    value Angle podDihedral source configuration.podDihedral;
    value Boolean engineDetails source configuration.engineDetails;
    value Boolean blendedWingBody source configuration.blendedWingBody;
    value Length bwbCentreChord source configuration.bwbCentreChord;
    value Real bwbCentreThickness source configuration.bwbCentreThickness;
    value Length bwbBlendY source configuration.bwbBlendY;
    value Length bwbBlendX source configuration.bwbBlendX;
    value Length bwbBlendChord source configuration.bwbBlendChord;
    value Real bwbBlendThickness source configuration.bwbBlendThickness;
    value Length bwbWingRootY source configuration.bwbWingRootY;
    value Length bwbWingRootX source configuration.bwbWingRootX;
    value Length bwbWingRootChord source configuration.bwbWingRootChord;
    value Length bwbFinY source configuration.bwbFinY;
    value Real bwbFinFraction source configuration.bwbFinFraction;
    value Length bwbEngineY source configuration.bwbEngineY;
    value Real bwbEngineFraction source configuration.bwbEngineFraction;
    value Length bwbEngineZ source configuration.bwbEngineZ;
    output List<Surface> fuselageSkins source algorithm.fuselageSkins.items;
    output List<Solid> noseTip source algorithm.noseTip.items;
    output List<Solid> windshield source algorithm.windshield.items;
    output List<Solid> windows source algorithm.allWindows.items;
    output List<Solid> fuselageStructure source algorithm.fuselageStructure.items;
    output List<Solid> bodyRibs source algorithm.bodyRibs.items;
    output List<Solid> bodySpars source algorithm.bodySpars.items;
    output List<Curve> bodyLines source algorithm.bodyLines.items;
    output List<Solid> cabinFloor source algorithm.cabinFloor.items;
    output List<Solid> wingRibs source algorithm.wingRibs.items;
    output List<Solid> wingSpars source algorithm.wingSpars.items;
    output List<Curve> wingLines source algorithm.wingLines.items;
    output List<Solid> finRibs source algorithm.finRibs.items;
    output List<Solid> finSpars source algorithm.finSpars.items;
    output List<Curve> finLines source algorithm.finLines.items;
    output List<Solid> rudder source algorithm.rudder.items;
    output List<Solid> tailplaneRibs source algorithm.tailplaneRibs.items;
    output List<Solid> tailplaneSpars source algorithm.tailplaneSpars.items;
    output List<Curve> tailplaneLines source algorithm.tailplaneLines.items;
    output List<Solid> elevator source algorithm.elevator.items;
    output List<Surface> nacelleSkins source algorithm.nacelleSkins.items;
    output List<Solid> nacelleSolids source algorithm.nacelleSolids.items;
    output List<Solid> pylons source algorithm.pylons.items;
    output Length fuselageLength source algorithm.fuselageLength;
    output Length wingSpan source algorithm.wingSpan;
  }
  configuration {
    parameter Length radius domain [0.5 m,4 m] default 2 m;
    parameter Length noseLength domain [1 m,10 m] default 4.4 m;
    parameter Length noseCabinLength domain [0.5 m,10 m] default 2 m;
    parameter Real noseBluntness domain [0,1] default 0.55;
    parameter Length noseDroop domain [-1 m,2 m] default 0.35 m;
    parameter Length barrelLength domain [1 m,60 m] default 16 m;
    parameter Length aftCabinLength domain [0.5 m,20 m] default 3 m;
    parameter Length coneLength domain [1 m,30 m] default 9 m;
    parameter Length tailEndRadius domain [0.05 m,2 m] default 0.3 m;
    parameter Length upsweep domain [-1 m,4 m] default 1.1 m;
    parameter Length framePitch domain [0.2 m,2 m] default 2 m;
    parameter Integer stringerCount domain [4,60] default 12;
    parameter Boolean fuselageDetails default false;
    parameter Length wingX domain [0 m,80 m] default 13.5 m;
    parameter Length wingZ domain [-4 m,4 m] default -1.1 m;
    parameter Length semiSpan domain [1 m,40 m] default 15 m;
    parameter Length wingRootChord domain [0.5 m,15 m] default 6 m;
    parameter Length wingTipChord domain [0.2 m,10 m] default 1.6 m;
    parameter Length wingSweep domain [-5 m,20 m] default 6.5 m;
    parameter Length wingTipRise domain [-2 m,5 m] default 1 m;
    parameter Angle wingTipTwist domain [-10 deg,10 deg] default -3 deg;
    parameter Real wingThickness domain [0.06,0.2] default 0.12;
    parameter Length wingRibSpacing domain [0.2 m,10 m] default 1.5 m;
    parameter Boolean wingDetails default false;
    parameter Length finX domain [0 m,100 m] default 27.5 m;
    parameter Length finHeight domain [0.5 m,15 m] default 6 m;
    parameter Length finRootChord domain [0.5 m,15 m] default 5.5 m;
    parameter Length finTipChord domain [0.2 m,10 m] default 1.8 m;
    parameter Length finSweep domain [-2 m,15 m] default 4.5 m;
    parameter Boolean tTail default false;
    parameter Length tailplaneX domain [0 m,100 m] default 29.5 m;
    parameter Length tailplaneSemiSpan domain [0.5 m,15 m] default 6 m;
    parameter Length tailplaneRootChord domain [0.3 m,10 m] default 3.6 m;
    parameter Length tailplaneTipChord domain [0.2 m,10 m] default 1.3 m;
    parameter Length tailplaneSweep domain [-2 m,10 m] default 3 m;
    parameter Angle tailplaneDihedral domain [-20 deg,30 deg] default 6 deg;
    parameter Length tailRibSpacing domain [0.2 m,5 m] default 1.5 m;
    parameter Boolean tailDetails default false;
    parameter Boolean aftEngines default false;
    parameter Length nacelleLength domain [0.5 m,10 m] default 4.3 m;
    parameter Length nacelleRadius domain [0.1 m,3 m] default 1.05 m;
    parameter Length engineY domain [0.5 m,40 m] default 5.8 m;
    parameter Length engineDrop domain [0.5 m,10 m] default 2 m;
    parameter Length aftEngineX domain [0 m,100 m] default 25 m;
    parameter Length podDistance domain [0.5 m,20 m] default 3.6 m;
    parameter Angle podDihedral domain [-20 deg,40 deg] default 5 deg;
    parameter Boolean engineDetails default false;
    parameter Boolean blendedWingBody default false;
    parameter Length bwbCentreChord domain [5 m,100 m] default 32 m;
    parameter Real bwbCentreThickness domain [0.06,0.3] default 0.16;
    parameter Length bwbBlendY domain [0.5 m,50 m] default 9 m;
    parameter Length bwbBlendX domain [0 m,100 m] default 15 m;
    parameter Length bwbBlendChord domain [0.5 m,100 m] default 15 m;
    parameter Real bwbBlendThickness domain [0.06,0.3] default 0.13;
    parameter Length bwbWingRootY domain [1 m,60 m] default 13 m;
    parameter Length bwbWingRootX domain [0 m,100 m] default 20 m;
    parameter Length bwbWingRootChord domain [0.5 m,50 m] default 8 m;
    parameter Length bwbFinY domain [0 m,60 m] default 8.5 m;
    parameter Real bwbFinFraction domain [0.02,0.98] default 0.6;
    parameter Length bwbEngineY domain [0 m,60 m] default 4 m;
    parameter Real bwbEngineFraction domain [0.02,0.98] default 0.7;
    parameter Length bwbEngineZ domain [0.5 m,20 m] default 4.2 m;
  }
  algorithm {
    // Aircraft axes: x aft from the nose tip, y to the right wing, z up.
    // Tube fuselage stations: nose tip at 0, nose section to noseEnd, barrel to aftStart, aft section to tailEnd.
    let Length noseEnd = inputs.noseLength + inputs.noseCabinLength;
    let Length aftStart = algorithm.noseEnd + inputs.barrelLength;
    let Length aftLength = inputs.aftCabinLength + inputs.coneLength;
    let Length tubeLength = algorithm.aftStart + algorithm.aftLength;
    let Length fuselageLength = if inputs.blendedWingBody then inputs.bwbCentreChord else algorithm.tubeLength;
    let Length floorZ = -0.35 * inputs.radius;

    // --- Fuselage: the tube (nose, barrel and aft section, built along +x) or the blended wing body.
    // Both branches append to the same lists; the Flatten calls after the branches make the outputs.
    let List<List<Surface>> skinRows = [];
    let List<List<Solid>> tipRows = [];
    let List<List<Solid>> shieldRows = [];
    let List<List<Solid>> windowRows = [];
    let List<List<Solid>> structureRows = [];
    let List<List<Solid>> bodyRibRows = [];
    let List<List<Solid>> bodySparRows = [];
    let List<List<Curve>> bodyLineRows = [];
    let List<List<Solid>> cabinRows = [];
    if inputs.blendedWingBody {
      module BWBConfigurator.BWBConfigurator body;
      body.centreChord = inputs.bwbCentreChord; body.centreThickness = inputs.bwbCentreThickness;
      body.blendY = inputs.bwbBlendY; body.blendX = inputs.bwbBlendX; body.blendChord = inputs.bwbBlendChord; body.blendThickness = inputs.bwbBlendThickness;
      body.wingRootY = inputs.bwbWingRootY; body.wingRootX = inputs.bwbWingRootX; body.wingRootChord = inputs.bwbWingRootChord; body.wingRootThickness = inputs.wingThickness;
      body.ribSpacing = inputs.wingRibSpacing; body.details = inputs.fuselageDetails;
      append body.ribs to bodyRibRows; append body.spars to bodySparRows;
      append body.lines to bodyLineRows; append body.cabinFloor to cabinRows;
    } else {
      module NoseConfigurator.NoseConfigurator nose;
      nose.startX = algorithm.noseEnd; nose.direction = -1; nose.radius = inputs.radius;
      nose.noseLength = inputs.noseLength; nose.cabinLength = inputs.noseCabinLength;
      nose.bluntness = inputs.noseBluntness; nose.droop = inputs.noseDroop; nose.floorZ = algorithm.floorZ; nose.noseSections = 10;
      nose.maxFramePitch = inputs.framePitch; nose.stringerCount = inputs.stringerCount; nose.details = inputs.fuselageDetails;
      module FuselageConfigurator.FuselageConfigurator barrel;
      barrel.startX = algorithm.aftStart; barrel.direction = -1; barrel.length = inputs.barrelLength; barrel.radius = inputs.radius;
      barrel.floorZ = algorithm.floorZ; barrel.maxFramePitch = inputs.framePitch; barrel.stringerCount = inputs.stringerCount;
      barrel.details = inputs.fuselageDetails;
      module AftFuselageConfigurator.AftFuselageConfigurator aft;
      aft.startX = algorithm.aftStart; aft.direction = -1; aft.radius = inputs.radius;
      aft.cabinLength = inputs.aftCabinLength; aft.coneLength = inputs.coneLength;
      aft.endRadius = inputs.tailEndRadius; aft.upsweep = inputs.upsweep; aft.floorZ = algorithm.floorZ; aft.coneSections = 16;
      aft.bulkheadDistance = inputs.aftCabinLength + 0.25 * inputs.coneLength; aft.lastFrame = inputs.aftCabinLength + 0.85 * inputs.coneLength;
      aft.maxFramePitch = inputs.framePitch; aft.stringerCount = inputs.stringerCount; aft.details = inputs.fuselageDetails;
      let List<Surface> tubeSkins = [nose.noseSkin, nose.cabinSkin, barrel.skin, aft.cabinSkin, aft.coneSkin];
      let List<Solid> tip = [nose.noseTip];
      append tubeSkins to skinRows; append tip to tipRows; append nose.windshield to shieldRows;
      append nose.windows to windowRows; append barrel.windows to windowRows; append aft.windows to windowRows;
      append nose.frames to structureRows; append nose.bulkhead to structureRows; append nose.floorBeams to structureRows;
      append nose.stanchions to structureRows; append nose.stringers to structureRows;
      append barrel.frames to structureRows; append barrel.floorBeams to structureRows;
      append barrel.stanchions to structureRows; append barrel.stringers to structureRows;
      append aft.frames to structureRows; append aft.bulkhead to structureRows; append aft.floorBeams to structureRows;
      append aft.stanchions to structureRows; append aft.stringers to structureRows;
    }
    module Collections.Lists.Flatten<Surface> fuselageSkins;
    module Collections.Lists.Flatten<Solid> noseTip;
    module Collections.Lists.Flatten<Solid> windshield;
    module Collections.Lists.Flatten<Solid> allWindows;
    module Collections.Lists.Flatten<Solid> fuselageStructure;
    module Collections.Lists.Flatten<Solid> bodyRibs;
    module Collections.Lists.Flatten<Solid> bodySpars;
    module Collections.Lists.Flatten<Curve> bodyLines;
    module Collections.Lists.Flatten<Solid> cabinFloor;
    fuselageSkins.rows = algorithm.skinRows; noseTip.rows = algorithm.tipRows; windshield.rows = algorithm.shieldRows;
    allWindows.rows = algorithm.windowRows; fuselageStructure.rows = algorithm.structureRows;
    bodyRibs.rows = algorithm.bodyRibRows; bodySpars.rows = algorithm.bodySparRows; bodyLines.rows = algorithm.bodyLineRows; cabinFloor.rows = algorithm.cabinRows;

    // --- Wing: on the tube, where the plane z = wingZ cuts the barrel circle; on the blended wing body,
    // at the body's wing root. One pair of calls, placed by conditions.
    check inputs.blendedWingBody or inputs.wingX >= algorithm.noseEnd;
    check inputs.blendedWingBody or inputs.wingX + inputs.wingRootChord <= algorithm.aftStart;
    let Real zRatio = if inputs.blendedWingBody then 0 else inputs.wingZ / inputs.radius;
    check algorithm.zRatio * algorithm.zRatio < 1;
    module Collections.Math.SquareRootReal rootSide;
    rootSide.value = 1 - algorithm.zRatio * algorithm.zRatio;
    let Length wingRoot = if inputs.blendedWingBody then inputs.bwbWingRootY else inputs.radius * rootSide.root;
    let Length wingRootX = if inputs.blendedWingBody then inputs.bwbWingRootX else inputs.wingX;
    let Length wingRootZ = if inputs.blendedWingBody then 0 m else inputs.wingZ;
    let Length rootChord = if inputs.blendedWingBody then inputs.bwbWingRootChord else inputs.wingRootChord;
    let Length wingSpan = 2 * (algorithm.wingRoot + inputs.semiSpan);
    module WingConfigurator.WingConfigurator rightWing;
    rightWing.side = 1; rightWing.originX = algorithm.wingRootX; rightWing.originZ = algorithm.wingRootZ; rightWing.rootOffset = algorithm.wingRoot;
    rightWing.span = inputs.semiSpan; rightWing.rootChord = algorithm.rootChord; rightWing.tipChord = inputs.wingTipChord;
    rightWing.sweep = inputs.wingSweep; rightWing.tipRise = inputs.wingTipRise; rightWing.tipTwist = inputs.wingTipTwist;
    rightWing.thickness = inputs.wingThickness; rightWing.maxRibSpacing = inputs.wingRibSpacing; rightWing.details = inputs.wingDetails;
    module WingConfigurator.WingConfigurator leftWing;
    leftWing.side = -1; leftWing.originX = algorithm.wingRootX; leftWing.originZ = algorithm.wingRootZ; leftWing.rootOffset = algorithm.wingRoot;
    leftWing.span = inputs.semiSpan; leftWing.rootChord = algorithm.rootChord; leftWing.tipChord = inputs.wingTipChord;
    leftWing.sweep = inputs.wingSweep; leftWing.tipRise = inputs.wingTipRise; leftWing.tipTwist = inputs.wingTipTwist;
    leftWing.thickness = inputs.wingThickness; leftWing.maxRibSpacing = inputs.wingRibSpacing; leftWing.details = inputs.wingDetails;
    // The front and rear spars continue through the fuselage, from root rib to root rib: the wing box.
    module Geometry.Curves.TwoPointLine frontCarry;
    module Geometry.Curves.TwoPointLine rearCarry;
    frontCarry.startPoint = rightWing.frontSparPoints[0]; frontCarry.endPoint = leftWing.frontSparPoints[0];
    rearCarry.startPoint = rightWing.rearSparPoints[0]; rearCarry.endPoint = leftWing.rearSparPoints[0];
    module Geometry.Solids.CylindersAlongLines wingBox;
    wingBox.axes = [frontCarry.line, rearCarry.line]; wingBox.radius = 0.035 m;
    module Collections.Lists.Flatten<Solid> wingRibs;
    wingRibs.rows = [rightWing.ribs, leftWing.ribs];
    module Collections.Lists.Flatten<Solid> wingSpars;
    wingSpars.rows = [rightWing.spars, leftWing.spars, wingBox.solids];
    module Collections.Lists.Flatten<Curve> wingLines;
    wingLines.rows = [rightWing.stringers, leftWing.stringers];

    // --- Fins. Tube: one fin on the tail cone, its root at the lower of the cone's top heights at the root's ends.
    // Blended wing body: two fins at y = ±bwbFinY, their root leading edge at bwbFinFraction of the local body chord,
    // the root at the lower of the body's half thicknesses at the root's ends.
    module AftFuselageConfigurator.library.AftShape finFront;
    finFront.d = if inputs.blendedWingBody then 0 m else inputs.finX - algorithm.aftStart; finFront.cabinLength = inputs.aftCabinLength; finFront.coneLength = inputs.coneLength;
    finFront.radius = inputs.radius; finFront.endRadius = inputs.tailEndRadius; finFront.upsweep = inputs.upsweep;
    module AftFuselageConfigurator.library.AftShape finBack;
    finBack.d = if inputs.blendedWingBody then 0 m else inputs.finX + inputs.finRootChord - algorithm.aftStart; finBack.cabinLength = inputs.aftCabinLength; finBack.coneLength = inputs.coneLength;
    finBack.radius = inputs.radius; finBack.endRadius = inputs.tailEndRadius; finBack.upsweep = inputs.upsweep;
    let Length topFront = finFront.centerZ + finFront.sectionRadius;
    let Length topBack = finBack.centerZ + finBack.sectionRadius;
    module BWBConfigurator.library.BWBSection bodyFinFront;
    bodyFinFront.y = inputs.bwbFinY; bodyFinFront.fraction = inputs.bwbFinFraction;
      bodyFinFront.centreChord = inputs.bwbCentreChord; bodyFinFront.centreThickness = inputs.bwbCentreThickness;
      bodyFinFront.blendY = inputs.bwbBlendY; bodyFinFront.blendX = inputs.bwbBlendX; bodyFinFront.blendChord = inputs.bwbBlendChord; bodyFinFront.blendThickness = inputs.bwbBlendThickness;
      bodyFinFront.wingRootY = inputs.bwbWingRootY; bodyFinFront.wingRootX = inputs.bwbWingRootX; bodyFinFront.wingRootChord = inputs.bwbWingRootChord; bodyFinFront.wingRootThickness = inputs.wingThickness;
    module BWBConfigurator.library.BWBSection bodyFinBack;
    bodyFinBack.y = inputs.bwbFinY; bodyFinBack.fraction = if inputs.blendedWingBody then inputs.bwbFinFraction + inputs.finRootChord / bodyFinFront.chord else 0.5;
      bodyFinBack.centreChord = inputs.bwbCentreChord; bodyFinBack.centreThickness = inputs.bwbCentreThickness;
      bodyFinBack.blendY = inputs.bwbBlendY; bodyFinBack.blendX = inputs.bwbBlendX; bodyFinBack.blendChord = inputs.bwbBlendChord; bodyFinBack.blendThickness = inputs.bwbBlendThickness;
      bodyFinBack.wingRootY = inputs.bwbWingRootY; bodyFinBack.wingRootX = inputs.bwbWingRootX; bodyFinBack.wingRootChord = inputs.bwbWingRootChord; bodyFinBack.wingRootThickness = inputs.wingThickness;
    let Length tubeFinRoot = if algorithm.topFront < algorithm.topBack then algorithm.topFront else algorithm.topBack;
    let Length bodyFinRoot = if bodyFinFront.halfThickness < bodyFinBack.halfThickness then bodyFinFront.halfThickness else bodyFinBack.halfThickness;
    let Length finRoot = if inputs.blendedWingBody then algorithm.bodyFinRoot else algorithm.tubeFinRoot;
    let Length finX = if inputs.blendedWingBody then bodyFinFront.x else inputs.finX;
    let List<Real> finSides = if inputs.blendedWingBody then [1, -1] else [0];
    let List<List<Solid>> finRibRows = [];
    let List<List<Solid>> finSparRows = [];
    let List<List<Curve>> finLineRows = [];
    let List<List<Solid>> rudderRows = [];
    for each s in algorithm.finSides {
      module TailConfigurator.VerticalTail fin;
      fin.originX = algorithm.finX; fin.originY = s * inputs.bwbFinY; fin.rootOffset = algorithm.finRoot; fin.height = inputs.finHeight;
      fin.rootChord = inputs.finRootChord; fin.tipChord = inputs.finTipChord; fin.sweep = inputs.finSweep;
      fin.maxRibSpacing = inputs.tailRibSpacing; fin.details = inputs.tailDetails;
      fin.rudderHinge = if inputs.tailDetails then 0.7 else 1;
      append fin.ribs to finRibRows; append fin.spars to finSparRows; append fin.stringers to finLineRows; append fin.rudder to rudderRows;
    }
    module Collections.Lists.Flatten<Solid> finRibs;
    module Collections.Lists.Flatten<Solid> finSpars;
    module Collections.Lists.Flatten<Curve> finLines;
    module Collections.Lists.Flatten<Solid> rudder;
    finRibs.rows = algorithm.finRibRows; finSpars.rows = algorithm.finSparRows; finLines.rows = algorithm.finLineRows; rudder.rows = algorithm.rudderRows;

    // Rudder and elevator are details: without tail details the tails are made without them.
    // --- Tailplane (tube only): on the cone (conventional) or on top of the fin (T-tail). One call, placed by conditions.
    let List<List<Solid>> tailplaneRibRows = [];
    let List<List<Solid>> tailplaneSparRows = [];
    let List<List<Curve>> tailplaneLineRows = [];
    let List<List<Solid>> elevatorRows = [];
    if not inputs.blendedWingBody {
      // Conventional: the root ribs sit on the cone side at the root trailing edge, where the cone is narrower.
      module AftFuselageConfigurator.library.AftShape tailplaneCone;
      tailplaneCone.d = if inputs.tTail then 0 m else inputs.tailplaneX + inputs.tailplaneRootChord - algorithm.aftStart;
      tailplaneCone.cabinLength = inputs.aftCabinLength; tailplaneCone.coneLength = inputs.coneLength;
      tailplaneCone.radius = inputs.radius; tailplaneCone.endRadius = inputs.tailEndRadius; tailplaneCone.upsweep = inputs.upsweep;
      // T-tail: the root leading edge at the fin tip's leading edge, the roots half a fin tip thickness apart.
      module TailConfigurator.HorizontalTail tailplane;
      tailplane.originX = if inputs.tTail then inputs.finX + inputs.finSweep else inputs.tailplaneX;
      tailplane.originZ = if inputs.tTail then algorithm.finRoot + inputs.finHeight else tailplaneCone.centerZ;
      tailplane.rootOffset = if inputs.tTail then 0.05 * inputs.finTipChord else tailplaneCone.sectionRadius;
      tailplane.semiSpan = inputs.tailplaneSemiSpan; tailplane.rootChord = inputs.tailplaneRootChord; tailplane.tipChord = inputs.tailplaneTipChord;
      tailplane.sweep = inputs.tailplaneSweep; tailplane.dihedral = inputs.tailplaneDihedral;
      tailplane.maxRibSpacing = inputs.tailRibSpacing; tailplane.details = inputs.tailDetails;
      tailplane.elevatorHinge = if inputs.tailDetails then 0.7 else 1;
      append tailplane.ribs to tailplaneRibRows; append tailplane.spars to tailplaneSparRows; append tailplane.carryThrough to tailplaneSparRows;
      append tailplane.stringers to tailplaneLineRows; append tailplane.elevator to elevatorRows;
    }
    module Collections.Lists.Flatten<Solid> tailplaneRibs;
    module Collections.Lists.Flatten<Solid> tailplaneSpars;
    module Collections.Lists.Flatten<Curve> tailplaneLines;
    module Collections.Lists.Flatten<Solid> elevator;
    tailplaneRibs.rows = algorithm.tailplaneRibRows; tailplaneSpars.rows = algorithm.tailplaneSparRows;
    tailplaneLines.rows = algorithm.tailplaneLineRows; elevator.rows = algorithm.elevatorRows;

    // --- Engines: on top of the blended wing body, or (tube) two pods under the wings or on the aft fuselage.
    // Pylon sizes follow the nacelle length.
    let Length L = inputs.nacelleLength;
    let List<List<Surface>> nacelleSkinRows = [];
    let List<List<Solid>> solidRows = [];
    let List<List<Solid>> pylonRows = [];
    if inputs.blendedWingBody {
      // The pylon stands on the body: its root leading edge at bwbEngineFraction of the local chord, its root
      // at the lower of the body's half thicknesses at the root's ends. The nacelle axis is at height bwbEngineZ.
      module BWBConfigurator.library.BWBSection mountFront;
      mountFront.y = inputs.bwbEngineY; mountFront.fraction = inputs.bwbEngineFraction;
      mountFront.centreChord = inputs.bwbCentreChord; mountFront.centreThickness = inputs.bwbCentreThickness;
      mountFront.blendY = inputs.bwbBlendY; mountFront.blendX = inputs.bwbBlendX; mountFront.blendChord = inputs.bwbBlendChord; mountFront.blendThickness = inputs.bwbBlendThickness;
      mountFront.wingRootY = inputs.bwbWingRootY; mountFront.wingRootX = inputs.bwbWingRootX; mountFront.wingRootChord = inputs.bwbWingRootChord; mountFront.wingRootThickness = inputs.wingThickness;
      module BWBConfigurator.library.BWBSection mountBack;
      mountBack.y = inputs.bwbEngineY; mountBack.fraction = inputs.bwbEngineFraction + 0.5 * algorithm.L / mountFront.chord;
      mountBack.centreChord = inputs.bwbCentreChord; mountBack.centreThickness = inputs.bwbCentreThickness;
      mountBack.blendY = inputs.bwbBlendY; mountBack.blendX = inputs.bwbBlendX; mountBack.blendChord = inputs.bwbBlendChord; mountBack.blendThickness = inputs.bwbBlendThickness;
      mountBack.wingRootY = inputs.bwbWingRootY; mountBack.wingRootX = inputs.bwbWingRootX; mountBack.wingRootChord = inputs.bwbWingRootChord; mountBack.wingRootThickness = inputs.wingThickness;
      let Length bodySeat = if mountFront.halfThickness < mountBack.halfThickness then mountFront.halfThickness else mountBack.halfThickness;
      for each side in [1, -1] {
        module PylonConfigurator.library.PylonNacelle pod;
        pod.originX = mountFront.x + 0.1 * algorithm.L - 0.3 * algorithm.L; pod.centerY = side * inputs.bwbEngineY; pod.centerZ = inputs.bwbEngineZ;
        pod.length = algorithm.L; pod.radius = inputs.nacelleRadius;
        pod.seatStart = 0.3 * algorithm.L; pod.seatLength = 0.4 * algorithm.L; pod.details = inputs.engineDetails;
        let Length pylonHeight = inputs.bwbEngineZ - pod.seatRadius - bodySeat;
        check pylonHeight >= 0.3 m;
        module TailConfigurator.VerticalTail pylon;
        pylon.originX = mountFront.x; pylon.originY = side * inputs.bwbEngineY; pylon.rootOffset = bodySeat; pylon.height = pylonHeight;
        pylon.rootChord = 0.5 * algorithm.L; pylon.tipChord = 0.4 * algorithm.L; pylon.sweep = 0.1 * algorithm.L;
        pylon.thickness = 0.16; pylon.rudderHinge = 1; pylon.maxRibSpacing = 0.8 m; pylon.sparRadius = 0.03 m; pylon.details = inputs.engineDetails;
        let List<Surface> podSkins = [pod.cowl, pod.duct, pod.coreCowl, pod.inletCone, pod.plug];
        append podSkins to nacelleSkinRows;
        append pod.tips to solidRows; append pod.frames to solidRows; append pod.stringers to solidRows;
        append pylon.ribs to pylonRows; append pylon.spars to pylonRows;
      }
    } else {
      if inputs.aftEngines {
        // The pylon root trailing edge decides the fuselage section the pylons sit on.
        module AftFuselageConfigurator.library.AftShape mount;
        mount.d = inputs.aftEngineX + 0.69 * algorithm.L - algorithm.aftStart; mount.cabinLength = inputs.aftCabinLength; mount.coneLength = inputs.coneLength;
        mount.radius = inputs.radius; mount.endRadius = inputs.tailEndRadius; mount.upsweep = inputs.upsweep;
        module PylonConfigurator.AftPylonPair pods;
        pods.mountX = inputs.aftEngineX; pods.fuselageRadius = mount.sectionRadius; pods.fuselageCenterZ = mount.centerZ;
        pods.podDistance = inputs.podDistance; pods.dihedral = inputs.podDihedral;
        pods.nacelleLength = algorithm.L; pods.nacelleRadius = inputs.nacelleRadius;
        pods.pylonStart = 0.23 * algorithm.L; pods.rootChord = 0.69 * algorithm.L; pods.tipChord = 0.5 * algorithm.L; pods.sweep = 0.19 * algorithm.L;
        pods.details = inputs.engineDetails;
        append pods.cowls to nacelleSkinRows; append pods.ducts to nacelleSkinRows; append pods.coreCowls to nacelleSkinRows;
        append pods.inletCones to nacelleSkinRows; append pods.plugs to nacelleSkinRows;
        append pods.tips to solidRows; append pods.frames to solidRows; append pods.stringers to solidRows;
        append pods.pylonRibs to pylonRows; append pods.pylonSpars to pylonRows; append pods.carryThrough to pylonRows;
      } else {
        // Under the wings: the wing station above the engine gives the leading edge, chord and chord-plane height.
        check inputs.engineY > algorithm.wingRoot;
        check inputs.engineY < algorithm.wingRoot + inputs.semiSpan;
        let Real eta = (inputs.engineY - algorithm.wingRoot) / inputs.semiSpan;
        let Length chordHere = inputs.wingRootChord + eta * (inputs.wingTipChord - inputs.wingRootChord);
        let Length attachX = inputs.wingX + eta * inputs.wingSweep + 0.05 * chordHere;
        let Length wingHere = inputs.wingZ + eta * inputs.wingTipRise;
        for each side in [1, -1] {
          module PylonConfigurator.UnderWingPylon pod;
          pod.originX = attachX - 0.35 * algorithm.L; pod.centerY = side * inputs.engineY; pod.centerZ = wingHere - inputs.engineDrop;
          pod.wingZ = wingHere; pod.nacelleLength = algorithm.L; pod.nacelleRadius = inputs.nacelleRadius;
          pod.pylonStart = 0.25 * algorithm.L; pod.rootChord = 0.5 * algorithm.L; pod.tipChord = 0.35 * algorithm.L; pod.sweep = 0.1 * algorithm.L;
          pod.details = inputs.engineDetails;
          let List<Surface> podSkins = [pod.cowl, pod.duct, pod.coreCowl, pod.inletCone, pod.plug];
          append podSkins to nacelleSkinRows;
          append pod.tips to solidRows; append pod.frames to solidRows; append pod.stringers to solidRows;
          append pod.pylonRibs to pylonRows; append pod.pylonSpars to pylonRows;
        }
      }
    }
    module Collections.Lists.Flatten<Surface> nacelleSkins;
    nacelleSkins.rows = algorithm.nacelleSkinRows;
    module Collections.Lists.Flatten<Solid> nacelleSolids;
    nacelleSolids.rows = algorithm.solidRows;
    module Collections.Lists.Flatten<Solid> pylons;
    pylons.rows = algorithm.pylonRows;
  }
}

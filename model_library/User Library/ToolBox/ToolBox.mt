MT ToolBox {
  descriptor { role Assembly; version "0.4"; usage Instance; }
  about { summary "A steel cantilever tool box, shown open, with its tools. Three levels: a deep base bin, and on each long side a lower and an upper tray carried on riveted link arms, so that the trays swing up and out in steps and stay level; openFraction closes (0) or opens (1) the linkage and lidAngle turns the hinged lids of the upper trays, each of which carries half of the carry handle. Divider walls make compartments of different sizes. In the base: a claw hammer, an adjustable wrench, a combination spanner and a junior hacksaw. Lower trays: a flat and a cross-head screwdriver, a wood chisel, a spirit level and a tape measure. Upper trays: a ratchet with six sockets, five hex keys, a utility knife, combination pliers, and four small bins of bolts, nuts, washers and screws. Every tool is a class of the library of this project, modelled at its own origin and put in place by one RigidJoint onto a seat on the base or tray it lies in, so the contents of a tray move with it; the box's base is the grounded part and the floor heights come from the box class. Nothing overlaps."; }
  outputs {
    output Solid base source steps.box.base;
    output Solid lowerTrayFront source steps.box.lowerTrayFront;
    output Solid lowerTrayBack source steps.box.lowerTrayBack;
    output Solid upperTrayFront source steps.box.upperTrayFront;
    output Solid upperTrayBack source steps.box.upperTrayBack;
    output Solid lidFront source steps.box.lidFront;
    output Solid lidBack source steps.box.lidBack;
    output Solid handleFront source steps.box.handleFront;
    output Solid handleBack source steps.box.handleBack;
    output Solid gripFront source steps.box.gripFront;
    output Solid gripBack source steps.box.gripBack;
    output Solid hasp source steps.box.hasp;
    output Solid staple source steps.box.staple;
    output List<Solid> arms source steps.box.arms;
    output List<Solid> feet source steps.box.feet;
    output Solid hammerHead source steps.hammerHead;
    output Solid hammerShaft source steps.hammerShaft;
    output Solid hammerGrip source steps.hammerGrip;
    output Solid wrenchBody source steps.wrenchBody;
    output Solid wrenchJaw source steps.wrenchJaw;
    output Solid wrenchWorm source steps.wrenchWorm;
    output Solid spanner source steps.spanner;
    output Solid hacksawFrame source steps.hacksawFrame;
    output Solid hacksawBlade source steps.hacksawBlade;
    output Solid hacksawGrip source steps.hacksawGrip;
    output Solid screwdriverHandle source steps.screwdriverHandle;
    output Solid screwdriverShaft source steps.screwdriverShaft;
    output Solid phillipsHandle source steps.phillipsHandle;
    output Solid phillipsShaft source steps.phillipsShaft;
    output Solid chiselHandle source steps.chiselHandle;
    output Solid chiselFerrule source steps.chiselFerrule;
    output Solid chiselBlade source steps.chiselBlade;
    output Solid levelBody source steps.levelBody;
    output Solid levelCapA source steps.levelCapA;
    output Solid levelCapB source steps.levelCapB;
    output Solid levelVialLevel source steps.levelVialLevel;
    output Solid levelVialPlumb source steps.levelVialPlumb;
    output Solid levelVialAngle source steps.levelVialAngle;
    output Solid tapeCase source steps.tapeCase;
    output Solid tapeBlade source steps.tapeBlade;
    output Solid tapeLock source steps.tapeLock;
    output Solid tapeLabel source steps.tapeLabel;
    output Solid ratchetBody source steps.ratchetBody;
    output Solid ratchetRing source steps.ratchetRing;
    output Solid ratchetGrip source steps.ratchetGrip;
    output List<Solid> sockets source steps.socketsInUpperTrayFront.solids;
    output List<Solid> hexKeys source steps.hexKeysInUpperTrayFront.solids;
    output List<Solid> bolts source steps.boltsInUpperTrayBack.solids;
    output List<Solid> nuts source steps.nutsInUpperTrayBack.solids;
    output List<Solid> washers source steps.washersInUpperTrayBack.solids;
    output List<Solid> screws source steps.screwsInUpperTrayBack.solids;
    output Solid knifeBody source steps.knifeBody;
    output Solid knifeBlade source steps.knifeBlade;
    output Solid knifeSlide source steps.knifeSlide;
    output Solid knifeScrew source steps.knifeScrew;
    output Solid pliersHalfA source steps.pliersHalfA;
    output Solid pliersHalfB source steps.pliersHalfB;
    output Solid pliersRivet source steps.pliersRivet;
    output Solid pliersGripA source steps.pliersGripA;
    output Solid pliersGripB source steps.pliersGripB;
  }
  parameters {
    // 0 = closed (trays stacked over the base), 1 = open (trays stepped out)
    parameter Real openFraction domain [0,1] default 1;
    parameter Angle lidAngle domain [0 deg,180 deg] default 105 deg;
  }
  steps {
    // ---- the box: base (grounded: nothing moves it), four trays on their link arms, two lids with the handle halves and the hasp, eight arms, four feet
    module ToolBox.Assemblies.CantileverToolBox box;
    box.openFraction = inputs.openFraction;
    box.lidAngle = inputs.lidAngle;

    // floors as the box stands now (its outputs: the floor heights, trays closed, and how far the trays have swung out and up).
    // Tools get 0.05 mm of air (gap) so that touching faces do not read as overlaps.
    let Length gap = 0.05 mm;
    let Length lowerOut = box.lowerOut;
    let Length upperOut = box.upperOut;
    let Length floorBase = box.baseFloor;
    let Length floorLower = box.lowerFloor + box.lowerUp;
    let Length floorUpper = box.upperFloor + box.upperUp;

    // every tool is modelled at its own origin; one seat (a JointOrigin on the base or tray it lies in) and one RigidJoint per tool put all its bodies there
    module Geometry.Points.PointXYZ toolOrigin;
    toolOrigin.x = 0 mm; toolOrigin.y = 0 mm; toolOrigin.z = 0 mm;

    // ---- base bin: the big tools lie on its floor
    // claw hammer along the middle, head to the right, claw pointing to the front
    module ToolBox.Parts.Made.ClawHammer hammer;
    module Geometry.Points.PointXYZ hammerInBasePlace;
    hammerInBasePlace.x = 150 mm; hammerInBasePlace.y = 158 mm; hammerInBasePlace.z = floorBase;
    module Geometry.Joints.JointOrigin hammerInBaseSeat;
    hammerInBaseSeat.solid = box.base; hammerInBaseSeat.at = hammerInBasePlace.point; hammerInBaseSeat.name = "hammer";
    module Geometry.Joints.RigidJoint hammerInBase;
    hammerInBase.solids = [hammer.head, hammer.shaft, hammer.grip]; hammerInBase.parent = hammerInBaseSeat.solid;
    hammerInBase.fromPoint = toolOrigin.point; hammerInBase.toPoint = hammerInBaseSeat.point;
    let Solid hammerHead = hammerInBase.solids[0];
    let Solid hammerShaft = hammerInBase.solids[1];
    let Solid hammerGrip = hammerInBase.solids[2];
    // adjustable wrench along the front
    module ToolBox.Parts.Made.AdjustableWrench wrench;
    module Geometry.Points.PointXYZ wrenchInBasePlace;
    wrenchInBasePlace.x = 30 mm; wrenchInBasePlace.y = 50 mm; wrenchInBasePlace.z = floorBase;
    module Geometry.Joints.JointOrigin wrenchInBaseSeat;
    wrenchInBaseSeat.solid = box.base; wrenchInBaseSeat.at = wrenchInBasePlace.point; wrenchInBaseSeat.name = "wrench";
    module Geometry.Joints.RigidJoint wrenchInBase;
    wrenchInBase.solids = [wrench.body, wrench.jaw, wrench.worm]; wrenchInBase.parent = wrenchInBaseSeat.solid;
    wrenchInBase.fromPoint = toolOrigin.point; wrenchInBase.toPoint = wrenchInBaseSeat.point;
    let Solid wrenchBody = wrenchInBase.solids[0];
    let Solid wrenchJaw = wrenchInBase.solids[1];
    let Solid wrenchWorm = wrenchInBase.solids[2];
    // combination spanner between them
    module ToolBox.Parts.Made.CombinationSpanner spannerTool;
    module Geometry.Points.PointXYZ spannerInBasePlace;
    spannerInBasePlace.x = 38 mm; spannerInBasePlace.y = 112 mm; spannerInBasePlace.z = floorBase;
    module Geometry.Joints.JointOrigin spannerInBaseSeat;
    spannerInBaseSeat.solid = box.base; spannerInBaseSeat.at = spannerInBasePlace.point; spannerInBaseSeat.name = "spanner";
    module Geometry.Joints.RigidJoint spannerInBase;
    spannerInBase.solids = [spannerTool.solid]; spannerInBase.parent = spannerInBaseSeat.solid;
    spannerInBase.fromPoint = toolOrigin.point; spannerInBase.toPoint = spannerInBaseSeat.point;
    let Solid spanner = spannerInBase.solids[0];
    // junior hacksaw in the front right corner, its handle in front of the hammer head
    module ToolBox.Parts.Made.JuniorHacksaw saw;
    module Geometry.Points.PointXYZ sawInBasePlace;
    sawInBasePlace.x = 262 mm; sawInBasePlace.y = 45 mm; sawInBasePlace.z = floorBase;
    module Geometry.Joints.JointOrigin sawInBaseSeat;
    sawInBaseSeat.solid = box.base; sawInBaseSeat.at = sawInBasePlace.point; sawInBaseSeat.name = "saw";
    module Geometry.Joints.RigidJoint sawInBase;
    sawInBase.solids = [saw.frame, saw.blade, saw.grip]; sawInBase.parent = sawInBaseSeat.solid;
    sawInBase.fromPoint = toolOrigin.point; sawInBase.toPoint = sawInBaseSeat.point;
    let Solid hacksawFrame = sawInBase.solids[0];
    let Solid hacksawBlade = sawInBase.solids[1];
    let Solid hacksawGrip = sawInBase.solids[2];

    // ---- lower front tray: two long compartments
    // flat and cross-head screwdrivers side by side, head to tail
    module ToolBox.Parts.Made.Screwdriver screwdriver;
    module Geometry.Points.PointXYZ screwdriverInLowerTrayFrontPlace;
    screwdriverInLowerTrayFrontPlace.x = 8 mm; screwdriverInLowerTrayFrontPlace.y = 103 mm - lowerOut; screwdriverInLowerTrayFrontPlace.z = floorLower;
    module Geometry.Joints.JointOrigin screwdriverInLowerTrayFrontSeat;
    screwdriverInLowerTrayFrontSeat.solid = box.lowerTrayFront; screwdriverInLowerTrayFrontSeat.at = screwdriverInLowerTrayFrontPlace.point; screwdriverInLowerTrayFrontSeat.name = "screwdriver";
    module Geometry.Joints.RigidJoint screwdriverInLowerTrayFront;
    screwdriverInLowerTrayFront.solids = [screwdriver.handle, screwdriver.shaft]; screwdriverInLowerTrayFront.parent = screwdriverInLowerTrayFrontSeat.solid;
    screwdriverInLowerTrayFront.fromPoint = toolOrigin.point; screwdriverInLowerTrayFront.toPoint = screwdriverInLowerTrayFrontSeat.point;
    let Solid screwdriverHandle = screwdriverInLowerTrayFront.solids[0];
    let Solid screwdriverShaft = screwdriverInLowerTrayFront.solids[1];
    module ToolBox.Parts.Made.PhillipsScrewdriver phillips;
    module Geometry.Points.PointXYZ phillipsInLowerTrayFrontPlace;
    phillipsInLowerTrayFrontPlace.x = 252 mm; phillipsInLowerTrayFrontPlace.y = 66 mm - lowerOut; phillipsInLowerTrayFrontPlace.z = floorLower;
    module Geometry.Joints.JointOrigin phillipsInLowerTrayFrontSeat;
    phillipsInLowerTrayFrontSeat.solid = box.lowerTrayFront; phillipsInLowerTrayFrontSeat.at = phillipsInLowerTrayFrontPlace.point; phillipsInLowerTrayFrontSeat.name = "phillips";
    module Geometry.Joints.RigidJoint phillipsInLowerTrayFront;
    phillipsInLowerTrayFront.solids = [phillips.handle, phillips.shaft]; phillipsInLowerTrayFront.parent = phillipsInLowerTrayFrontSeat.solid;
    phillipsInLowerTrayFront.fromPoint = toolOrigin.point; phillipsInLowerTrayFront.toPoint = phillipsInLowerTrayFrontSeat.point; phillipsInLowerTrayFront.angle = 180 deg;
    let Solid phillipsHandle = phillipsInLowerTrayFront.solids[0];
    let Solid phillipsShaft = phillipsInLowerTrayFront.solids[1];
    // wood chisel
    module ToolBox.Parts.Made.WoodChisel chisel;
    module Geometry.Points.PointXYZ chiselInLowerTrayFrontPlace;
    chiselInLowerTrayFrontPlace.x = 268 mm; chiselInLowerTrayFrontPlace.y = 100 mm - lowerOut; chiselInLowerTrayFrontPlace.z = floorLower + gap;
    module Geometry.Joints.JointOrigin chiselInLowerTrayFrontSeat;
    chiselInLowerTrayFrontSeat.solid = box.lowerTrayFront; chiselInLowerTrayFrontSeat.at = chiselInLowerTrayFrontPlace.point; chiselInLowerTrayFrontSeat.name = "chisel";
    module Geometry.Joints.RigidJoint chiselInLowerTrayFront;
    chiselInLowerTrayFront.solids = [chisel.handle, chisel.ferrule, chisel.blade]; chiselInLowerTrayFront.parent = chiselInLowerTrayFrontSeat.solid;
    chiselInLowerTrayFront.fromPoint = toolOrigin.point; chiselInLowerTrayFront.toPoint = chiselInLowerTrayFrontSeat.point;
    let Solid chiselHandle = chiselInLowerTrayFront.solids[0];
    let Solid chiselFerrule = chiselInLowerTrayFront.solids[1];
    let Solid chiselBlade = chiselInLowerTrayFront.solids[2];

    // ---- lower back tray: the spirit level in the long compartment, the tape measure (turned a quarter turn) in the short one
    module ToolBox.Parts.Made.SpiritLevel level;
    module Geometry.Points.PointXYZ levelInLowerTrayBackPlace;
    levelInLowerTrayBackPlace.x = 8 mm; levelInLowerTrayBackPlace.y = 131 mm + lowerOut; levelInLowerTrayBackPlace.z = floorLower + gap;
    module Geometry.Joints.JointOrigin levelInLowerTrayBackSeat;
    levelInLowerTrayBackSeat.solid = box.lowerTrayBack; levelInLowerTrayBackSeat.at = levelInLowerTrayBackPlace.point; levelInLowerTrayBackSeat.name = "level";
    module Geometry.Joints.RigidJoint levelInLowerTrayBack;
    levelInLowerTrayBack.solids = [level.body, level.capA, level.capB, level.levelVial, level.plumbVial, level.angleVial]; levelInLowerTrayBack.parent = levelInLowerTrayBackSeat.solid;
    levelInLowerTrayBack.fromPoint = toolOrigin.point; levelInLowerTrayBack.toPoint = levelInLowerTrayBackSeat.point;
    let Solid levelBody = levelInLowerTrayBack.solids[0];
    let Solid levelCapA = levelInLowerTrayBack.solids[1];
    let Solid levelCapB = levelInLowerTrayBack.solids[2];
    let Solid levelVialLevel = levelInLowerTrayBack.solids[3];
    let Solid levelVialPlumb = levelInLowerTrayBack.solids[4];
    let Solid levelVialAngle = levelInLowerTrayBack.solids[5];
    module ToolBox.Parts.Made.TapeMeasure tape;
    module Geometry.Points.PointXYZ tapeInLowerTrayBackPlace;
    tapeInLowerTrayBackPlace.x = 486 mm; tapeInLowerTrayBackPlace.y = 131 mm + lowerOut; tapeInLowerTrayBackPlace.z = floorLower + gap;
    module Geometry.Joints.JointOrigin tapeInLowerTrayBackSeat;
    tapeInLowerTrayBackSeat.solid = box.lowerTrayBack; tapeInLowerTrayBackSeat.at = tapeInLowerTrayBackPlace.point; tapeInLowerTrayBackSeat.name = "tape";
    module Geometry.Joints.RigidJoint tapeInLowerTrayBack;
    tapeInLowerTrayBack.solids = [tape.body, tape.blade, tape.lock, tape.label]; tapeInLowerTrayBack.parent = tapeInLowerTrayBackSeat.solid;
    tapeInLowerTrayBack.fromPoint = toolOrigin.point; tapeInLowerTrayBack.toPoint = tapeInLowerTrayBackSeat.point; tapeInLowerTrayBack.angle = 90 deg;
    let Solid tapeCase = tapeInLowerTrayBack.solids[0];
    let Solid tapeBlade = tapeInLowerTrayBack.solids[1];
    let Solid tapeLock = tapeInLowerTrayBack.solids[2];
    let Solid tapeLabel = tapeInLowerTrayBack.solids[3];

    // ---- upper front tray: ratchet, sockets, hex keys
    module ToolBox.Parts.Made.Ratchet ratchetTool;
    module Geometry.Points.PointXYZ ratchetInUpperTrayFrontPlace;
    ratchetInUpperTrayFrontPlace.x = 23 mm; ratchetInUpperTrayFrontPlace.y = 70 mm - upperOut; ratchetInUpperTrayFrontPlace.z = floorUpper + gap;
    module Geometry.Joints.JointOrigin ratchetInUpperTrayFrontSeat;
    ratchetInUpperTrayFrontSeat.solid = box.upperTrayFront; ratchetInUpperTrayFrontSeat.at = ratchetInUpperTrayFrontPlace.point; ratchetInUpperTrayFrontSeat.name = "ratchet";
    module Geometry.Joints.RigidJoint ratchetInUpperTrayFront;
    ratchetInUpperTrayFront.solids = [ratchetTool.body, ratchetTool.ring, ratchetTool.grip]; ratchetInUpperTrayFront.parent = ratchetInUpperTrayFrontSeat.solid;
    ratchetInUpperTrayFront.fromPoint = toolOrigin.point; ratchetInUpperTrayFront.toPoint = ratchetInUpperTrayFrontSeat.point;
    let Solid ratchetBody = ratchetInUpperTrayFront.solids[0];
    let Solid ratchetRing = ratchetInUpperTrayFront.solids[1];
    let Solid ratchetGrip = ratchetInUpperTrayFront.solids[2];
    module ToolBox.Parts.Made.SocketRow socketRow;
    module Geometry.Points.PointXYZ socketsInUpperTrayFrontPlace;
    socketsInUpperTrayFrontPlace.x = 256.5 mm; socketsInUpperTrayFrontPlace.y = 64 mm - upperOut; socketsInUpperTrayFrontPlace.z = floorUpper + gap;
    module Geometry.Joints.JointOrigin socketsInUpperTrayFrontSeat;
    socketsInUpperTrayFrontSeat.solid = box.upperTrayFront; socketsInUpperTrayFrontSeat.at = socketsInUpperTrayFrontPlace.point; socketsInUpperTrayFrontSeat.name = "sockets";
    module Geometry.Joints.RigidJoint socketsInUpperTrayFront;
    socketsInUpperTrayFront.solids = socketRow.sockets; socketsInUpperTrayFront.parent = socketsInUpperTrayFrontSeat.solid;
    socketsInUpperTrayFront.fromPoint = toolOrigin.point; socketsInUpperTrayFront.toPoint = socketsInUpperTrayFrontSeat.point;
    module ToolBox.Parts.Made.HexKeySet keySet;
    module Geometry.Points.PointXYZ hexKeysInUpperTrayFrontPlace;
    hexKeysInUpperTrayFrontPlace.x = 452 mm; hexKeysInUpperTrayFrontPlace.y = 10 mm - upperOut; hexKeysInUpperTrayFrontPlace.z = floorUpper + gap;
    module Geometry.Joints.JointOrigin hexKeysInUpperTrayFrontSeat;
    hexKeysInUpperTrayFrontSeat.solid = box.upperTrayFront; hexKeysInUpperTrayFrontSeat.at = hexKeysInUpperTrayFrontPlace.point; hexKeysInUpperTrayFrontSeat.name = "hexKeys";
    module Geometry.Joints.RigidJoint hexKeysInUpperTrayFront;
    hexKeysInUpperTrayFront.solids = keySet.keys; hexKeysInUpperTrayFront.parent = hexKeysInUpperTrayFrontSeat.solid;
    hexKeysInUpperTrayFront.fromPoint = toolOrigin.point; hexKeysInUpperTrayFront.toPoint = hexKeysInUpperTrayFrontSeat.point; hexKeysInUpperTrayFront.angle = 90 deg;

    // ---- upper back tray: bolts, nuts, washers and screws in the four small bins; utility knife and pliers in the long compartment
    module ToolBox.Parts.Fasteners.FastenerAssortment fasteners;
    module Geometry.Points.PointXYZ boltsInUpperTrayBackPlace;
    boltsInUpperTrayBackPlace.x = 3 mm; boltsInUpperTrayBackPlace.y = 129.5 mm + upperOut; boltsInUpperTrayBackPlace.z = floorUpper + gap;
    module Geometry.Joints.JointOrigin boltsInUpperTrayBackSeat;
    boltsInUpperTrayBackSeat.solid = box.upperTrayBack; boltsInUpperTrayBackSeat.at = boltsInUpperTrayBackPlace.point; boltsInUpperTrayBackSeat.name = "bolts";
    module Geometry.Joints.RigidJoint boltsInUpperTrayBack;
    boltsInUpperTrayBack.solids = fasteners.bolts; boltsInUpperTrayBack.parent = boltsInUpperTrayBackSeat.solid;
    boltsInUpperTrayBack.fromPoint = toolOrigin.point; boltsInUpperTrayBack.toPoint = boltsInUpperTrayBackSeat.point;
    module Geometry.Points.PointXYZ nutsInUpperTrayBackPlace;
    nutsInUpperTrayBackPlace.x = 112.5 mm; nutsInUpperTrayBackPlace.y = 129.5 mm + upperOut; nutsInUpperTrayBackPlace.z = floorUpper + gap;
    module Geometry.Joints.JointOrigin nutsInUpperTrayBackSeat;
    nutsInUpperTrayBackSeat.solid = box.upperTrayBack; nutsInUpperTrayBackSeat.at = nutsInUpperTrayBackPlace.point; nutsInUpperTrayBackSeat.name = "nuts";
    module Geometry.Joints.RigidJoint nutsInUpperTrayBack;
    nutsInUpperTrayBack.solids = fasteners.nuts; nutsInUpperTrayBack.parent = nutsInUpperTrayBackSeat.solid;
    nutsInUpperTrayBack.fromPoint = toolOrigin.point; nutsInUpperTrayBack.toPoint = nutsInUpperTrayBackSeat.point;
    module Geometry.Points.PointXYZ washersInUpperTrayBackPlace;
    washersInUpperTrayBackPlace.x = 3 mm; washersInUpperTrayBackPlace.y = 190 mm + upperOut; washersInUpperTrayBackPlace.z = floorUpper + gap;
    module Geometry.Joints.JointOrigin washersInUpperTrayBackSeat;
    washersInUpperTrayBackSeat.solid = box.upperTrayBack; washersInUpperTrayBackSeat.at = washersInUpperTrayBackPlace.point; washersInUpperTrayBackSeat.name = "washers";
    module Geometry.Joints.RigidJoint washersInUpperTrayBack;
    washersInUpperTrayBack.solids = fasteners.washers; washersInUpperTrayBack.parent = washersInUpperTrayBackSeat.solid;
    washersInUpperTrayBack.fromPoint = toolOrigin.point; washersInUpperTrayBack.toPoint = washersInUpperTrayBackSeat.point;
    module Geometry.Points.PointXYZ screwsInUpperTrayBackPlace;
    screwsInUpperTrayBackPlace.x = 112.5 mm; screwsInUpperTrayBackPlace.y = 190 mm + upperOut; screwsInUpperTrayBackPlace.z = floorUpper + gap;
    module Geometry.Joints.JointOrigin screwsInUpperTrayBackSeat;
    screwsInUpperTrayBackSeat.solid = box.upperTrayBack; screwsInUpperTrayBackSeat.at = screwsInUpperTrayBackPlace.point; screwsInUpperTrayBackSeat.name = "screws";
    module Geometry.Joints.RigidJoint screwsInUpperTrayBack;
    screwsInUpperTrayBack.solids = fasteners.screws; screwsInUpperTrayBack.parent = screwsInUpperTrayBackSeat.solid;
    screwsInUpperTrayBack.fromPoint = toolOrigin.point; screwsInUpperTrayBack.toPoint = screwsInUpperTrayBackSeat.point;
    module ToolBox.Parts.Made.UtilityKnife knife;
    module Geometry.Points.PointXYZ knifeInUpperTrayBackPlace;
    knifeInUpperTrayBackPlace.x = 232 mm; knifeInUpperTrayBackPlace.y = 135 mm + upperOut; knifeInUpperTrayBackPlace.z = floorUpper + gap;
    module Geometry.Joints.JointOrigin knifeInUpperTrayBackSeat;
    knifeInUpperTrayBackSeat.solid = box.upperTrayBack; knifeInUpperTrayBackSeat.at = knifeInUpperTrayBackPlace.point; knifeInUpperTrayBackSeat.name = "knife";
    module Geometry.Joints.RigidJoint knifeInUpperTrayBack;
    knifeInUpperTrayBack.solids = [knife.body, knife.blade, knife.slide, knife.screw]; knifeInUpperTrayBack.parent = knifeInUpperTrayBackSeat.solid;
    knifeInUpperTrayBack.fromPoint = toolOrigin.point; knifeInUpperTrayBack.toPoint = knifeInUpperTrayBackSeat.point;
    let Solid knifeBody = knifeInUpperTrayBack.solids[0];
    let Solid knifeBlade = knifeInUpperTrayBack.solids[1];
    let Solid knifeSlide = knifeInUpperTrayBack.solids[2];
    let Solid knifeScrew = knifeInUpperTrayBack.solids[3];
    // the pliers rest on the rivet head and the grips, 1 mm below their own z = 0
    module ToolBox.Parts.Made.CombinationPliers pliers;
    module Geometry.Points.PointXYZ pliersInUpperTrayBackPlace;
    pliersInUpperTrayBackPlace.x = 360 mm; pliersInUpperTrayBackPlace.y = 215 mm + upperOut; pliersInUpperTrayBackPlace.z = floorUpper + 1 mm + gap;
    module Geometry.Joints.JointOrigin pliersInUpperTrayBackSeat;
    pliersInUpperTrayBackSeat.solid = box.upperTrayBack; pliersInUpperTrayBackSeat.at = pliersInUpperTrayBackPlace.point; pliersInUpperTrayBackSeat.name = "pliers";
    module Geometry.Joints.RigidJoint pliersInUpperTrayBack;
    pliersInUpperTrayBack.solids = [pliers.halfA, pliers.halfB, pliers.rivet, pliers.gripA, pliers.gripB]; pliersInUpperTrayBack.parent = pliersInUpperTrayBackSeat.solid;
    pliersInUpperTrayBack.fromPoint = toolOrigin.point; pliersInUpperTrayBack.toPoint = pliersInUpperTrayBackSeat.point;
    let Solid pliersHalfA = pliersInUpperTrayBack.solids[0];
    let Solid pliersHalfB = pliersInUpperTrayBack.solids[1];
    let Solid pliersRivet = pliersInUpperTrayBack.solids[2];
    let Solid pliersGripA = pliersInUpperTrayBack.solids[3];
    let Solid pliersGripB = pliersInUpperTrayBack.solids[4];
  }
}

MT ToolBox {
  descriptor { version "0.3"; usage Template; }
  naturalLanguage { summary "A steel cantilever tool box, shown open, with its tools. Three levels: a deep base bin, and on each long side a lower and an upper tray carried on riveted link arms, so that the trays swing up and out in steps and stay level; openFraction closes (0) or opens (1) the linkage and lidAngle turns the hinged lids of the upper trays, each of which carries half of the carry handle. Divider walls make compartments of different sizes. In the base: a claw hammer, an adjustable wrench, a combination spanner and a junior hacksaw. Lower trays: a flat and a cross-head screwdriver, a wood chisel, a spirit level and a tape measure. Upper trays: a ratchet with six sockets, five hex keys, a utility knife, combination pliers, and four small bins of bolts, nuts, washers and screws. Every part is a class of the library of this project, modelled at the origin and placed here with PlaceSolid; the contents of a tray move with it. Nothing overlaps."; }
  methodSignature {
    values configuration;
    output Solid base source algorithm.box.base;
    output Solid lowerTrayFront source algorithm.box.lowerTrayFront;
    output Solid lowerTrayBack source algorithm.box.lowerTrayBack;
    output Solid upperTrayFront source algorithm.box.upperTrayFront;
    output Solid upperTrayBack source algorithm.box.upperTrayBack;
    output Solid lidFront source algorithm.box.lidFront;
    output Solid lidBack source algorithm.box.lidBack;
    output Solid handleFront source algorithm.box.handleFront;
    output Solid handleBack source algorithm.box.handleBack;
    output Solid gripFront source algorithm.box.gripFront;
    output Solid gripBack source algorithm.box.gripBack;
    output Solid hasp source algorithm.box.hasp;
    output Solid staple source algorithm.box.staple;
    output List<Solid> arms source algorithm.box.arms;
    output List<Solid> feet source algorithm.box.feet;
    output Solid hammerHead source algorithm.hammerHead.solid;
    output Solid hammerShaft source algorithm.hammerShaft.solid;
    output Solid hammerGrip source algorithm.hammerGrip.solid;
    output Solid wrenchBody source algorithm.wrenchBody.solid;
    output Solid wrenchJaw source algorithm.wrenchJaw.solid;
    output Solid wrenchWorm source algorithm.wrenchWorm.solid;
    output Solid spanner source algorithm.spanner.solid;
    output Solid hacksawFrame source algorithm.hacksawFrame.solid;
    output Solid hacksawBlade source algorithm.hacksawBlade.solid;
    output Solid hacksawGrip source algorithm.hacksawGrip.solid;
    output Solid screwdriverHandle source algorithm.screwdriverHandle.solid;
    output Solid screwdriverShaft source algorithm.screwdriverShaft.solid;
    output Solid phillipsHandle source algorithm.phillipsHandle.solid;
    output Solid phillipsShaft source algorithm.phillipsShaft.solid;
    output Solid chiselHandle source algorithm.chiselHandle.solid;
    output Solid chiselFerrule source algorithm.chiselFerrule.solid;
    output Solid chiselBlade source algorithm.chiselBlade.solid;
    output Solid levelBody source algorithm.levelBody.solid;
    output Solid levelCapA source algorithm.levelCapA.solid;
    output Solid levelCapB source algorithm.levelCapB.solid;
    output Solid levelVialLevel source algorithm.levelVialLevel.solid;
    output Solid levelVialPlumb source algorithm.levelVialPlumb.solid;
    output Solid levelVialAngle source algorithm.levelVialAngle.solid;
    output Solid tapeCase source algorithm.tapeCase.solid;
    output Solid tapeBlade source algorithm.tapeBlade.solid;
    output Solid tapeLock source algorithm.tapeLock.solid;
    output Solid tapeLabel source algorithm.tapeLabel.solid;
    output Solid ratchetBody source algorithm.ratchetBody.solid;
    output Solid ratchetRing source algorithm.ratchetRing.solid;
    output Solid ratchetGrip source algorithm.ratchetGrip.solid;
    output List<Solid> sockets source algorithm.sockets.placed;
    output List<Solid> hexKeys source algorithm.hexKeys.placed;
    output List<Solid> bolts source algorithm.bolts.placed;
    output List<Solid> nuts source algorithm.nuts.placed;
    output List<Solid> washers source algorithm.washers.placed;
    output List<Solid> screws source algorithm.screws.placed;
    output Solid knifeBody source algorithm.knifeBody.solid;
    output Solid knifeBlade source algorithm.knifeBlade.solid;
    output Solid knifeSlide source algorithm.knifeSlide.solid;
    output Solid knifeScrew source algorithm.knifeScrew.solid;
    output Solid pliersHalfA source algorithm.pliersHalfA.solid;
    output Solid pliersHalfB source algorithm.pliersHalfB.solid;
    output Solid pliersRivet source algorithm.pliersRivet.solid;
    output Solid pliersGripA source algorithm.pliersGripA.solid;
    output Solid pliersGripB source algorithm.pliersGripB.solid;
  }
  configuration {
    // 0 = closed (trays stacked over the base), 1 = open (trays stepped out)
    parameter Real openFraction domain [0,1] default 1;
    parameter Angle lidAngle domain [0 deg,180 deg] default 105 deg;
  }
  algorithm {
    // the box: base, four trays, two lids with handle halves and a hasp, eight link arms, four feet; one corner at the origin, 500 x 250 mm closed
    module ToolBox.library.CantileverToolBox box;
    box.openFraction = inputs.openFraction;
    box.lidAngle = inputs.lidAngle;

    // where the floors are, and how far the trays have swung out and up. Tools get 0.05 mm of air (gap) so that touching faces do not read as overlaps.
    let Length gap = 0.05 mm;
    let Length lowerOut = box.lowerOut;
    let Length upperOut = box.upperOut;
    let Length floorBase = 2 mm;
    let Length floorLower = 116.7 mm + box.lowerUp;
    let Length floorUpper = 166.7 mm + box.upperUp;

    // ---- base bin: the big tools lie on its floor

    // claw hammer along the middle, head to the right, claw pointing to the front
    module ToolBox.library.ClawHammer hammer;
    module Geometry.Operations.PlaceSolid hammerHead;
    hammerHead.solid = hammer.head;
    hammerHead.dx = 150 mm;
    hammerHead.dy = 158 mm;
    hammerHead.dz = floorBase;
    module Geometry.Operations.PlaceSolid hammerShaft;
    hammerShaft.solid = hammer.shaft;
    hammerShaft.dx = 150 mm;
    hammerShaft.dy = 158 mm;
    hammerShaft.dz = floorBase;
    module Geometry.Operations.PlaceSolid hammerGrip;
    hammerGrip.solid = hammer.grip;
    hammerGrip.dx = 150 mm;
    hammerGrip.dy = 158 mm;
    hammerGrip.dz = floorBase;

    // adjustable wrench along the front
    module ToolBox.library.AdjustableWrench wrench;
    module Geometry.Operations.PlaceSolid wrenchBody;
    wrenchBody.solid = wrench.body;
    wrenchBody.dx = 30 mm;
    wrenchBody.dy = 50 mm;
    wrenchBody.dz = floorBase;
    module Geometry.Operations.PlaceSolid wrenchJaw;
    wrenchJaw.solid = wrench.jaw;
    wrenchJaw.dx = 30 mm;
    wrenchJaw.dy = 50 mm;
    wrenchJaw.dz = floorBase;
    module Geometry.Operations.PlaceSolid wrenchWorm;
    wrenchWorm.solid = wrench.worm;
    wrenchWorm.dx = 30 mm;
    wrenchWorm.dy = 50 mm;
    wrenchWorm.dz = floorBase;

    // combination spanner between them
    module ToolBox.library.CombinationSpanner spannerTool;
    module Geometry.Operations.PlaceSolid spanner;
    spanner.solid = spannerTool.solid;
    spanner.dx = 38 mm;
    spanner.dy = 112 mm;
    spanner.dz = floorBase;

    // junior hacksaw in the front right corner, its handle in front of the hammer head
    module ToolBox.library.JuniorHacksaw saw;
    module Geometry.Operations.PlaceSolid hacksawFrame;
    hacksawFrame.solid = saw.frame;
    hacksawFrame.dx = 262 mm;
    hacksawFrame.dy = 45 mm;
    hacksawFrame.dz = floorBase;
    module Geometry.Operations.PlaceSolid hacksawBlade;
    hacksawBlade.solid = saw.blade;
    hacksawBlade.dx = 262 mm;
    hacksawBlade.dy = 45 mm;
    hacksawBlade.dz = floorBase;
    module Geometry.Operations.PlaceSolid hacksawGrip;
    hacksawGrip.solid = saw.grip;
    hacksawGrip.dx = 262 mm;
    hacksawGrip.dy = 45 mm;
    hacksawGrip.dz = floorBase;

    // ---- lower front tray: two long compartments

    // flat and cross-head screwdrivers side by side, head to tail
    module ToolBox.library.Screwdriver screwdriver;
    module Geometry.Operations.PlaceSolid screwdriverHandle;
    screwdriverHandle.solid = screwdriver.handle;
    screwdriverHandle.dx = 8 mm;
    screwdriverHandle.dy = 103 mm - lowerOut;
    screwdriverHandle.dz = floorLower;
    module Geometry.Operations.PlaceSolid screwdriverShaft;
    screwdriverShaft.solid = screwdriver.shaft;
    screwdriverShaft.dx = 8 mm;
    screwdriverShaft.dy = 103 mm - lowerOut;
    screwdriverShaft.dz = floorLower;
    module ToolBox.library.PhillipsScrewdriver phillips;
    module Geometry.Operations.PlaceSolid phillipsHandle;
    phillipsHandle.solid = phillips.handle;
    phillipsHandle.angle = 180 deg;
    phillipsHandle.dx = 252 mm;
    phillipsHandle.dy = 66 mm - lowerOut;
    phillipsHandle.dz = floorLower;
    module Geometry.Operations.PlaceSolid phillipsShaft;
    phillipsShaft.solid = phillips.shaft;
    phillipsShaft.angle = 180 deg;
    phillipsShaft.dx = 252 mm;
    phillipsShaft.dy = 66 mm - lowerOut;
    phillipsShaft.dz = floorLower;

    // wood chisel
    module ToolBox.library.WoodChisel chisel;
    module Geometry.Operations.PlaceSolid chiselHandle;
    chiselHandle.solid = chisel.handle;
    chiselHandle.dx = 268 mm;
    chiselHandle.dy = 100 mm - lowerOut;
    chiselHandle.dz = floorLower + gap;
    module Geometry.Operations.PlaceSolid chiselFerrule;
    chiselFerrule.solid = chisel.ferrule;
    chiselFerrule.dx = 268 mm;
    chiselFerrule.dy = 100 mm - lowerOut;
    chiselFerrule.dz = floorLower + gap;
    module Geometry.Operations.PlaceSolid chiselBlade;
    chiselBlade.solid = chisel.blade;
    chiselBlade.dx = 268 mm;
    chiselBlade.dy = 100 mm - lowerOut;
    chiselBlade.dz = floorLower + gap;

    // ---- lower back tray: the spirit level in the long compartment, the tape measure (turned a quarter turn) in the short one
    module ToolBox.library.SpiritLevel level;
    module Geometry.Operations.PlaceSolid levelBody;
    levelBody.solid = level.body;
    levelBody.dx = 8 mm;
    levelBody.dy = 131 mm + lowerOut;
    levelBody.dz = floorLower + gap;
    module Geometry.Operations.PlaceSolid levelCapA;
    levelCapA.solid = level.capA;
    levelCapA.dx = 8 mm;
    levelCapA.dy = 131 mm + lowerOut;
    levelCapA.dz = floorLower + gap;
    module Geometry.Operations.PlaceSolid levelCapB;
    levelCapB.solid = level.capB;
    levelCapB.dx = 8 mm;
    levelCapB.dy = 131 mm + lowerOut;
    levelCapB.dz = floorLower + gap;
    module Geometry.Operations.PlaceSolid levelVialLevel;
    levelVialLevel.solid = level.levelVial;
    levelVialLevel.dx = 8 mm;
    levelVialLevel.dy = 131 mm + lowerOut;
    levelVialLevel.dz = floorLower + gap;
    module Geometry.Operations.PlaceSolid levelVialPlumb;
    levelVialPlumb.solid = level.plumbVial;
    levelVialPlumb.dx = 8 mm;
    levelVialPlumb.dy = 131 mm + lowerOut;
    levelVialPlumb.dz = floorLower + gap;
    module Geometry.Operations.PlaceSolid levelVialAngle;
    levelVialAngle.solid = level.angleVial;
    levelVialAngle.dx = 8 mm;
    levelVialAngle.dy = 131 mm + lowerOut;
    levelVialAngle.dz = floorLower + gap;
    module ToolBox.library.TapeMeasure tape;
    module Geometry.Operations.PlaceSolid tapeCase;
    tapeCase.solid = tape.body;
    tapeCase.angle = 90 deg;
    tapeCase.dx = 486 mm;
    tapeCase.dy = 131 mm + lowerOut;
    tapeCase.dz = floorLower + gap;
    module Geometry.Operations.PlaceSolid tapeBlade;
    tapeBlade.solid = tape.blade;
    tapeBlade.angle = 90 deg;
    tapeBlade.dx = 486 mm;
    tapeBlade.dy = 131 mm + lowerOut;
    tapeBlade.dz = floorLower + gap;
    module Geometry.Operations.PlaceSolid tapeLock;
    tapeLock.solid = tape.lock;
    tapeLock.angle = 90 deg;
    tapeLock.dx = 486 mm;
    tapeLock.dy = 131 mm + lowerOut;
    tapeLock.dz = floorLower + gap;
    module Geometry.Operations.PlaceSolid tapeLabel;
    tapeLabel.solid = tape.label;
    tapeLabel.angle = 90 deg;
    tapeLabel.dx = 486 mm;
    tapeLabel.dy = 131 mm + lowerOut;
    tapeLabel.dz = floorLower + gap;

    // ---- upper front tray: ratchet, sockets, hex keys
    module ToolBox.library.Ratchet ratchetTool;
    module Geometry.Operations.PlaceSolid ratchetBody;
    ratchetBody.solid = ratchetTool.body;
    ratchetBody.dx = 23 mm;
    ratchetBody.dy = 70 mm - upperOut;
    ratchetBody.dz = floorUpper + gap;
    module Geometry.Operations.PlaceSolid ratchetRing;
    ratchetRing.solid = ratchetTool.ring;
    ratchetRing.dx = 23 mm;
    ratchetRing.dy = 70 mm - upperOut;
    ratchetRing.dz = floorUpper + gap;
    module Geometry.Operations.PlaceSolid ratchetGrip;
    ratchetGrip.solid = ratchetTool.grip;
    ratchetGrip.dx = 23 mm;
    ratchetGrip.dy = 70 mm - upperOut;
    ratchetGrip.dz = floorUpper + gap;
    module ToolBox.library.SocketRow socketRow;
    module Geometry.Operations.PlaceSolids sockets;
    sockets.solids = socketRow.sockets;
    sockets.dx = 256.5 mm;
    sockets.dy = 64 mm - upperOut;
    sockets.dz = floorUpper + gap;
    module ToolBox.library.HexKeySet keySet;
    module Geometry.Operations.PlaceSolids hexKeys;
    hexKeys.solids = keySet.keys;
    hexKeys.angle = 90 deg;
    hexKeys.dx = 452 mm;
    hexKeys.dy = 10 mm - upperOut;
    hexKeys.dz = floorUpper + gap;

    // ---- upper back tray: bolts, nuts, washers and screws in the four small bins; utility knife and pliers in the long compartment
    module ToolBox.library.FastenerAssortment fasteners;
    module Geometry.Operations.PlaceSolids bolts;
    bolts.solids = fasteners.bolts;
    bolts.dx = 3 mm;
    bolts.dy = 129.5 mm + upperOut;
    bolts.dz = floorUpper;
    module Geometry.Operations.PlaceSolids nuts;
    nuts.solids = fasteners.nuts;
    nuts.dx = 112.5 mm;
    nuts.dy = 129.5 mm + upperOut;
    nuts.dz = floorUpper + gap;
    module Geometry.Operations.PlaceSolids washers;
    washers.solids = fasteners.washers;
    washers.dx = 3 mm;
    washers.dy = 190 mm + upperOut;
    washers.dz = floorUpper + gap;
    module Geometry.Operations.PlaceSolids screws;
    screws.solids = fasteners.screws;
    screws.dx = 112.5 mm;
    screws.dy = 190 mm + upperOut;
    screws.dz = floorUpper;
    module ToolBox.library.UtilityKnife knife;
    module Geometry.Operations.PlaceSolid knifeBody;
    knifeBody.solid = knife.body;
    knifeBody.dx = 232 mm;
    knifeBody.dy = 135 mm + upperOut;
    knifeBody.dz = floorUpper + gap;
    module Geometry.Operations.PlaceSolid knifeBlade;
    knifeBlade.solid = knife.blade;
    knifeBlade.dx = 232 mm;
    knifeBlade.dy = 135 mm + upperOut;
    knifeBlade.dz = floorUpper + gap;
    module Geometry.Operations.PlaceSolid knifeSlide;
    knifeSlide.solid = knife.slide;
    knifeSlide.dx = 232 mm;
    knifeSlide.dy = 135 mm + upperOut;
    knifeSlide.dz = floorUpper + gap;
    module Geometry.Operations.PlaceSolid knifeScrew;
    knifeScrew.solid = knife.screw;
    knifeScrew.dx = 232 mm;
    knifeScrew.dy = 135 mm + upperOut;
    knifeScrew.dz = floorUpper + gap;

    // the pliers rest on the rivet head and the grips, 1 mm below their own z = 0
    module ToolBox.library.CombinationPliers pliers;
    module Geometry.Operations.PlaceSolid pliersHalfA;
    pliersHalfA.solid = pliers.halfA;
    pliersHalfA.dx = 360 mm;
    pliersHalfA.dy = 215 mm + upperOut;
    pliersHalfA.dz = floorUpper + 1 mm + gap;
    module Geometry.Operations.PlaceSolid pliersHalfB;
    pliersHalfB.solid = pliers.halfB;
    pliersHalfB.dx = 360 mm;
    pliersHalfB.dy = 215 mm + upperOut;
    pliersHalfB.dz = floorUpper + 1 mm + gap;
    module Geometry.Operations.PlaceSolid pliersRivet;
    pliersRivet.solid = pliers.rivet;
    pliersRivet.dx = 360 mm;
    pliersRivet.dy = 215 mm + upperOut;
    pliersRivet.dz = floorUpper + 1 mm + gap;
    module Geometry.Operations.PlaceSolid pliersGripA;
    pliersGripA.solid = pliers.gripA;
    pliersGripA.dx = 360 mm;
    pliersGripA.dy = 215 mm + upperOut;
    pliersGripA.dz = floorUpper + 1 mm + gap;
    module Geometry.Operations.PlaceSolid pliersGripB;
    pliersGripB.solid = pliers.gripB;
    pliersGripB.dx = 360 mm;
    pliersGripB.dy = 215 mm + upperOut;
    pliersGripB.dz = floorUpper + 1 mm + gap;
  }
}

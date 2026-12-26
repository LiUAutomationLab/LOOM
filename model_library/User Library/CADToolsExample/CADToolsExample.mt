MT CADToolsExample {
  // The assembly: a controller stand. The front left leg stands over the origin; x along the stand, y to the back, z up from the floor.
  descriptor { role Assembly; version "0.1"; usage Instance; fixed ["stand"]; }

  about { summary "One small product that uses each kind of part tool once: a controller stand. A welded frame (weldments) carries a folded sheet-metal tray that slides between two sheet-metal guides; in the tray a machined plate holds a moulded housing with a hinged lid. Each part is its own file in Parts/Made, and the housing's injection mould is there too. Two joints move: traySlide pulls the tray out and lidAngle opens the lid; the plate, the housing and every screw travel with the tray."; }

  outputs {
    output List<Solid> ring source steps.stand.ring;
    output List<Solid> legs source steps.stand.legs;
    output Solid railLeft source steps.stand.railLeft;
    output Solid railRight source steps.stand.railRight;
    output List<Solid> gussets source steps.stand.gussets;
    output List<Solid> welds source steps.stand.welds;
    output Solid guideLeft source steps.guideLeft.solid;
    output Solid guideRight source steps.guideRight.solid;
    output List<Solid> leftScrews source steps.leftScrews.parts;
    output List<Solid> rightScrews source steps.rightScrews.parts;
    output Solid tray source steps.traySlides.solid;
    output Solid plate source steps.plateInTray.solid;
    output List<Solid> plateScrews source steps.plateScrews.parts;
    output Solid housing source steps.housingOnPlate.solid;
    output List<Solid> housingScrews source steps.housingScrews.parts;
    output Solid lid source steps.lidTurns.solid;
    output Solid hingePin source steps.pinInHousing.solid;
  }

  parameters {
    parameter Length height domain [0.3 m,1 m] default 0.45 m;
    parameter Length traySlide domain [0 m,0.06 m] default 0 m;
    parameter Angle lidAngle domain [0 deg,110 deg] default 75 deg;
  }

  steps {
    // the sizes the parts share
    let Length length = 0.5 m;
    let Length width = 0.32 m;
    let Length trayLength = 0.24 m;
    let Length trayDepth = 0.28 m;
    let Length sheet = 1.5 mm;                 // the tray's sheet
    let Length plateThickness = 8 mm;
    let Length housingLength = 0.15 m;
    let Length housingDepth = 0.1 m;
    let Length housingHeight = 0.05 m;
    let Length housingWall = 2.5 mm;
    let Angle draft = 1.5 deg;

    // ---- the welded frame, fixed in place (see the descriptor): the rest is joined to it
    module CADToolsExample.Parts.Made.WeldedStand stand;
    stand.length = length; stand.width = width; stand.height = inputs.height; stand.trayLength = trayLength;

    // ---- the guides: the same bracket twice, joined at the seats the stand gives, its upright beside the tray
    module CADToolsExample.Parts.Made.SheetMetalBracket guide;
    module Geometry.Joints.RigidJoint guideRight;
    guideRight.solid = guide.solid; guideRight.fromPoint = guide.corner; guideRight.parent = stand.railRight; guideRight.toPoint = stand.guideSeatRight;
    module Geometry.Joints.RigidJoint guideLeft;
    guideLeft.solid = guide.solid; guideLeft.fromPoint = guide.corner; guideLeft.parent = stand.railLeft; guideLeft.toPoint = stand.guideSeatLeft;
    guideLeft.angle = 180 deg;                                   // turned to face the other one
    module Geometry.Hardware.FastenersInHoles rightScrews;       // each screw is read from the holes: its size, its length and the thread it goes into
    rightScrews.joined = [guideRight.solid, stand.railRight]; rightScrews.washers = "none";
    module Geometry.Hardware.FastenersInHoles leftScrews;
    leftScrews.joined = [guideLeft.solid, stand.railLeft]; leftScrews.washers = "none";

    // ---- the tray slides forward on the two rails
    module CADToolsExample.Parts.Made.SheetMetalTray trayPart;
    trayPart.length = trayLength; trayPart.depth = trayDepth; trayPart.thickness = sheet;
    module Geometry.Joints.SliderJoint traySlides;
    traySlides.solid = trayPart.tray; traySlides.fromPoint = trayPart.runner; traySlides.fromNx = 0; traySlides.fromNy = -1; traySlides.fromNz = 0;
    traySlides.parent = stand.railLeft; traySlides.toPoint = stand.track; traySlides.toNx = 0; traySlides.toNy = -1; traySlides.toNz = 0;
    traySlides.offset = inputs.traySlide; traySlides.offsetMin = 0 mm; traySlides.offsetMax = 60 mm;   // the nuts under the tray would meet the front tube at 65 mm

    // ---- the machined plate on the tray's floor, M5 screws through both with the nuts under the tray
    module CADToolsExample.Parts.Made.MachinedPlate platePart;
    platePart.thickness = plateThickness;
    module Geometry.Joints.RigidJoint plateInTray;
    plateInTray.solid = platePart.solid; plateInTray.fromPoint = platePart.foot; plateInTray.parent = traySlides.solid; plateInTray.toPoint = trayPart.plateSeat;
    plateInTray.toFrame = "parent";                              // the seat is a point of the tray, so the plate follows the tray
    module Geometry.Hardware.FastenersInHoles plateScrews;
    plateScrews.joined = [plateInTray.solid, traySlides.solid];

    // ---- the housing on the plate, M4 screws through its floor into the plate's tapped holes
    module CADToolsExample.Parts.Made.MouldedHousing housingPart;
    housingPart.length = housingLength; housingPart.depth = housingDepth; housingPart.height = housingHeight; housingPart.wall = housingWall; housingPart.draft = draft;
    module Geometry.Joints.RigidJoint housingOnPlate;
    housingOnPlate.solid = housingPart.solid; housingOnPlate.fromPoint = housingPart.foot; housingOnPlate.parent = plateInTray.solid; housingOnPlate.toPoint = platePart.housingSeat;
    housingOnPlate.toFrame = "parent";
    module Geometry.Hardware.FastenersInHoles housingScrews;
    housingScrews.joined = [housingOnPlate.solid, plateInTray.solid]; housingScrews.washers = "none";

    // ---- the lid turns on the housing's hinge pin: 0 deg closed, 110 deg its stop
    let Length rimSpread = housingHeight * tan(draft);           // how far each wall leans out at the rim
    module CADToolsExample.Parts.Made.HingedLid lidPart;
    lidPart.length = housingLength + 2 * rimSpread; lidPart.depth = housingDepth + 2 * rimSpread;
    module Geometry.Joints.RevoluteJoint lidTurns;
    lidTurns.solid = lidPart.lid; lidTurns.fromPoint = lidPart.hinge; lidTurns.fromNx = -1; lidTurns.fromNy = 0; lidTurns.fromNz = 0;
    lidTurns.parent = housingOnPlate.solid; lidTurns.toPoint = housingPart.hinge; lidTurns.toNx = -1; lidTurns.toNy = 0; lidTurns.toNz = 0; lidTurns.toFrame = "parent";
    lidTurns.angle = inputs.lidAngle; lidTurns.angleMin = 0 deg; lidTurns.angleMax = 110 deg;
    module Geometry.Joints.RigidJoint pinInHousing;
    pinInHousing.solid = lidPart.pin; pinInHousing.fromPoint = lidPart.hinge; pinInHousing.parent = housingOnPlate.solid; pinInHousing.toPoint = housingPart.hinge;
    pinInHousing.toFrame = "parent";
  }
}

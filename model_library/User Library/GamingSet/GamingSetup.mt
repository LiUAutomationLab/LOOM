MT GamingSetup {
  descriptor { version "0.1"; usage Instance; }
  naturalLanguage { summary "The IKEA gaming set as one scene: the UTESPELARE desk (805.076.27), the STYRSPEL chair (805.220.34) pulled up to it and the UPPSPEL drawer unit (805.076.32) under the desk top. It places the three models of this folder (GamingDesk, GamingChair, GamingCabinet), which keep their own sizes. The chair and the drawer unit take their accent colour from here. Positions are set from the front edge and the left end of the desk."; }
  methodSignature {
    values configuration;
    output List<Solid> desk source algorithm.deskPlaced.placed;
    output List<Solid> chair source algorithm.chairPlaced.placed;
    output List<Solid> cabinet source algorithm.cabinetPlaced.placed;
  }
  configuration {
    parameter Length deskLength domain [0.8 m,2.5 m] default 1.6 m;   // width of the desk (IKEA UTESPELARE: 160 cm)
    parameter Length deskHeight domain [0.68 m,0.78 m] default 0.73 m;   // height of the desk top (IKEA: adjustable 68-78 cm)
    parameter Length chairSeatHeight domain [0.48 m,0.59 m] default 0.52 m;   // seat height of the chair (IKEA STYRSPEL: 48-59 cm)
    parameter Length chairDistance domain [0.2 m,0.9 m] default 0.4 m;   // how far the middle of the chair base is from the front edge of the desk
    parameter Length chairShift domain [-0.6 m,0.6 m] default 0 m;   // how far the chair sits to the left (minus) or right (plus) of the middle of the desk
    parameter Length cabinetX domain [0.1 m,1.3 m] default 1 m;   // distance from the left end of the desk to the left side of the drawer unit
    parameter Length cabinetY domain [0 m,0.3 m] default 0.1 m;   // distance from the front edge of the desk to the front of the drawer unit
    parameter String deskTopColour default "MDF #202225";   // material of the desk top
    parameter String accentColour default "ABS Plastic #c8102e";   // chair headrest and armrest pads and the drawer fronts: IKEA Accent Red, Blue, Purple, Green, Orange, Yellow or Light Grey
  }

  algorithm {
    // The three IKEA models, each built where it was designed: the desk with its front edge on y = 0 and its left end on x = 0,
    // the chair (facing +X) with its base centred on the origin, the drawer unit (front facing -Y) with a corner on the origin.
    module GamingSet.GamingDesk desk;
    module GamingSet.GamingChair chair;
    module GamingSet.GamingCabinet cabinet;
    desk.deskLength = inputs.deskLength; desk.deskHeight = inputs.deskHeight; desk.topColour = inputs.deskTopColour;
    chair.seatHeight = inputs.chairSeatHeight; chair.accentColour = inputs.accentColour;
    cabinet.frontColour = inputs.accentColour;

    let List<Solid> deskParts = [];
    append desk.topFront to deskParts;
    append desk.topBack to deskParts;
    append desk.leftBar to deskParts;
    append desk.leftLegFront to deskParts;
    append desk.leftLegBack to deskParts;
    append desk.rightBar to deskParts;
    append desk.rightLegFront to deskParts;
    append desk.rightLegBack to deskParts;
    append desk.trayFloor to deskParts;
    append desk.trayFrontLip to deskParts;
    append desk.trayBackLip to deskParts;
    let List<Solid> chairParts = [];
    append chair.seat to chairParts;
    append chair.mechanism to chairParts;
    append chair.column to chairParts;
    append chair.hub to chairParts;
    append chair.baseArm0 to chairParts;
    append chair.castor0 to chairParts;
    append chair.baseArm1 to chairParts;
    append chair.castor1 to chairParts;
    append chair.baseArm2 to chairParts;
    append chair.castor2 to chairParts;
    append chair.baseArm3 to chairParts;
    append chair.castor3 to chairParts;
    append chair.baseArm4 to chairParts;
    append chair.castor4 to chairParts;
    append chair.backMesh to chairParts;
    append chair.backRailLeft to chairParts;
    append chair.backRailRight to chairParts;
    append chair.headPost to chairParts;
    append chair.headPad to chairParts;
    append chair.armLeftLink to chairParts;
    append chair.armLeftPost to chairParts;
    append chair.armLeftPad to chairParts;
    append chair.armRightLink to chairParts;
    append chair.armRightPost to chairParts;
    append chair.armRightPad to chairParts;
    let List<Solid> cabinetParts = [];
    append cabinet.carcass to cabinetParts;
    append cabinet.largeFront to cabinetParts;
    append cabinet.smallFront to cabinetParts;
    append cabinet.largeHandle to cabinetParts;
    append cabinet.smallHandle to cabinetParts;
    append cabinet.hook to cabinetParts;
    append cabinet.castor0 to cabinetParts;
    append cabinet.castor1 to cabinetParts;
    append cabinet.castor2 to cabinetParts;
    append cabinet.castor3 to cabinetParts;

    // Place them: the desk stays where it is; the chair is turned a quarter turn to face the desk and set in front of it;
    // the drawer unit slides in under the desk top, front to the front.
    module Geometry.Operations.PlaceSolids deskPlaced;
    deskPlaced.solids = deskParts;
    deskPlaced.angle = 0 deg;
    deskPlaced.dx = 0 m;
    deskPlaced.dy = 0 m;
    deskPlaced.dz = 0 m;
    module Geometry.Operations.PlaceSolids chairPlaced;
    chairPlaced.solids = chairParts;
    chairPlaced.angle = 90 deg;
    chairPlaced.dx = inputs.deskLength / 2 + inputs.chairShift;
    chairPlaced.dy = 0 m - inputs.chairDistance;
    chairPlaced.dz = 0 m;
    module Geometry.Operations.PlaceSolids cabinetPlaced;
    cabinetPlaced.solids = cabinetParts;
    cabinetPlaced.angle = 0 deg;
    cabinetPlaced.dx = inputs.cabinetX;
    cabinetPlaced.dy = inputs.cabinetY;
    cabinetPlaced.dz = 0 m;
  }
}

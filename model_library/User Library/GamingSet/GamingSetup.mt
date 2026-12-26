MT GamingSetup {
  descriptor { role Assembly; version "0.1"; usage Instance; }
  about { summary "The IKEA gaming set as an assembly: the UTESPELARE desk (805.076.27) standing on the floor as the fixed base, the STYRSPEL chair (805.220.34) turned to face it and set in front of it, and the UPPSPEL drawer unit (805.076.32) under the desk top. It places the three models of this folder (GamingDesk, GamingChair, GamingCabinet), which keep their own sizes, by rigid joints on the desk. The chair and the drawer unit take their accent colour from here. Positions are set from the front edge and the left end of the desk."; }
  outputs {
    output List<Solid> desk source steps.deskOnFloor.solids;
    output List<Solid> chair source steps.chairAtDesk.solids;
    output List<Solid> cabinet source steps.cabinetUnderDesk.solids;
  }
  parameters {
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

  steps {
    // The three models, each built where it was designed: the desk with its front edge on y = 0 and its left end on x = 0,
    // the chair (facing +X) with its base centred on the origin, the drawer unit (front facing -Y) with a corner on the origin.
    module GamingSet.Parts.Bought.GamingDesk desk;
    desk.deskLength = inputs.deskLength;
    desk.deskHeight = inputs.deskHeight;
    desk.topColour = inputs.deskTopColour;
    module GamingSet.Parts.Bought.GamingChair chair;
    chair.seatHeight = inputs.chairSeatHeight;
    chair.accentColour = inputs.accentColour;
    module GamingSet.Parts.Bought.GamingCabinet cabinet;
    cabinet.frontColour = inputs.accentColour;

    // The bodies of each model, to place as one: the desk's one by one, the chair's and the drawer unit's by group.
    let List<Solid> deskParts = [desk.topFront, desk.topBack, desk.leftBar, desk.leftLegFront, desk.leftLegBack, desk.rightBar,
                                 desk.rightLegFront, desk.rightLegBack, desk.trayFloor, desk.trayFrontLip, desk.trayBackLip];
    let List<Solid> chairParts = [chair.seat, chair.mechanism, chair.column, chair.hub, chair.backMesh, chair.headPost, chair.headPad];
    for each group in [chair.baseArms, chair.castors, chair.backRails, chair.armLinks, chair.armPosts, chair.armPads] {
      for each piece in group { append piece to chairParts; }
    }
    let List<Solid> cabinetParts = [cabinet.carcass, cabinet.largeFront, cabinet.smallFront, cabinet.largeHandle, cabinet.smallHandle, cabinet.hook];
    for each piece in cabinet.castors { append piece to cabinetParts; }

    // Frames: each model's own origin, and the places on the floor in front of and under the desk.
    module Geometry.Points.PointXYZ partOrigin;
    partOrigin.x = 0 m; partOrigin.y = 0 m; partOrigin.z = 0 m;
    module Geometry.Points.PointXYZ chairPlace;
    chairPlace.x = inputs.deskLength / 2 + inputs.chairShift; chairPlace.y = 0 m - inputs.chairDistance; chairPlace.z = 0 m;
    module Geometry.Points.PointXYZ cabinetPlace;
    cabinetPlace.x = inputs.cabinetX; cabinetPlace.y = inputs.cabinetY; cabinetPlace.z = 0 m;

    // The desk is the fixed base: it stands where it was designed, on the floor.
    module Geometry.Joints.RigidJoint deskOnFloor;
    deskOnFloor.solids = deskParts;
    deskOnFloor.fromPoint = partOrigin.point;
    deskOnFloor.toPoint = partOrigin.point;
    let Solid deskTop = deskOnFloor.solids[0];

    // The chair, turned a quarter turn about the vertical to face the desk, in front of it.
    module Geometry.Joints.RigidJoint chairAtDesk;
    chairAtDesk.solids = chairParts;
    chairAtDesk.parent = deskTop;
    chairAtDesk.fromPoint = partOrigin.point;
    chairAtDesk.toPoint = chairPlace.point;
    chairAtDesk.angle = 90 deg;

    // The drawer unit under the desk top, front to the front.
    module Geometry.Joints.RigidJoint cabinetUnderDesk;
    cabinetUnderDesk.solids = cabinetParts;
    cabinetUnderDesk.parent = deskTop;
    cabinetUnderDesk.fromPoint = partOrigin.point;
    cabinetUnderDesk.toPoint = cabinetPlace.point;
  }
}

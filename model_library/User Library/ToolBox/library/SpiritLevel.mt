MT SpiritLevel {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "A 400 mm box-section spirit level lying on its side on the plane z = 0, in the corner x >= 0, y >= 0, 50 mm wide and 22 mm thick: a rounded aluminium body with a window for the level vial (open to the top edge), two round windows for the plumb vial and the 45 degree vial, three vials (round bars across their windows, their ends held in the body) and a rubber cap on each end. Six bodies: body, two caps, three vials."; }
  methodSignature {
    values configuration;
    output Solid body source algorithm.bodyTagged.solid;
    output Solid capA source algorithm.capATagged.solid;
    output Solid capB source algorithm.capBTagged.solid;
    output Solid levelVial source algorithm.levelVialTagged.solid;
    output Solid plumbVial source algorithm.plumbVialTagged.solid;
    output Solid angleVial source algorithm.angleVialTagged.solid;
  }
  configuration {
    parameter Length length domain [300 mm,1200 mm] default 400 mm;
    parameter String bodyMaterial default "Aluminium 6061 #f2c318";
  }
  algorithm {
    let Length len = inputs.length;
    let Length mid = len / 2;
    let Length zc = 11 mm;
    module ToolBox.library.TbBlock bar;
    bar.sizeX = len; bar.sizeY = 50 mm; bar.sizeZ = 22 mm;
    module Geometry.Operations.FilletEdges barRound;
    barRound.solid = bar.solid; barRound.radius = 2.5 mm; barRound.selector = "parallel-x";

    // window for the level vial, with a notch to the top edge so the bubble shows from above
    module ToolBox.library.TbBlock window;
    window.x = mid - 27 mm; window.y = 29 mm; window.z = -1 mm;
    window.sizeX = 54 mm; window.sizeY = 16 mm; window.sizeZ = 24 mm;
    module Geometry.Operations.FilletEdges windowRound;
    windowRound.solid = window.solid; windowRound.radius = 5 mm; windowRound.selector = "parallel-z";
    module Geometry.Boolean.BooleanDifference cut_1;
    cut_1.target = barRound.solid; cut_1.tool = windowRound.solid;
    module ToolBox.library.TbBlock notch;
    notch.x = mid - 14 mm; notch.y = 43 mm; notch.z = 5 mm;
    notch.sizeX = 28 mm; notch.sizeY = 8 mm; notch.sizeZ = 12 mm;
    module Geometry.Boolean.BooleanDifference cut_2;
    cut_2.target = cut_1.solid; cut_2.tool = notch.solid;
    // round windows near the ends
    module ToolBox.library.DrillAcross cut_3;
    cut_3.solid = cut_2.solid; cut_3.radius = 14 mm;
    cut_3.x1 = 62 mm; cut_3.y1 = 25 mm; cut_3.z1 = -1 mm;
    cut_3.x2 = 62 mm; cut_3.y2 = 25 mm; cut_3.z2 = 23 mm;
    module ToolBox.library.DrillAcross cut_4;
    cut_4.solid = cut_3.solid; cut_4.radius = 14 mm;
    cut_4.x1 = len - 62 mm; cut_4.y1 = 25 mm; cut_4.z1 = -1 mm;
    cut_4.x2 = len - 62 mm; cut_4.y2 = 25 mm; cut_4.z2 = 23 mm;
    // two hand slots between the windows
    module ToolBox.library.TbBlock slot;
    slot.x = mid - 108 mm; slot.y = 17 mm; slot.z = -1 mm;
    slot.sizeX = 60 mm; slot.sizeY = 16 mm; slot.sizeZ = 24 mm;
    module Geometry.Operations.FilletEdges slotRound;
    slotRound.solid = slot.solid; slotRound.radius = 7.5 mm; slotRound.selector = "parallel-z";
    module Geometry.Boolean.BooleanDifference cut_5;
    cut_5.target = cut_4.solid; cut_5.tool = slotRound.solid;
    module Geometry.Operations.TranslateSolid slotB;
    slotB.solid = slotRound.solid; slotB.dx = 156 mm;
    module Geometry.Boolean.BooleanDifference cut_6;
    cut_6.target = cut_5.solid; cut_6.tool = slotB.solid;

    // vials: each is longer than its window, so its ends sit in the body
    module ToolBox.library.TbRod levelVial;
    levelVial.x1 = mid - 30 mm; levelVial.y1 = 37 mm; levelVial.z1 = zc;
    levelVial.x2 = mid + 30 mm; levelVial.y2 = 37 mm; levelVial.z2 = zc;
    levelVial.radius = 5 mm;
    module ToolBox.library.TbRod plumbVial;
    plumbVial.x1 = 62 mm; plumbVial.y1 = 9 mm; plumbVial.z1 = zc;
    plumbVial.x2 = 62 mm; plumbVial.y2 = 41 mm; plumbVial.z2 = zc;
    plumbVial.radius = 4.5 mm;
    module ToolBox.library.TbRod angleVial;
    angleVial.x1 = len - 62 mm - 11.3 mm; angleVial.y1 = 25 mm - 11.3 mm; angleVial.z1 = zc;
    angleVial.x2 = len - 62 mm + 11.3 mm; angleVial.y2 = 25 mm + 11.3 mm; angleVial.z2 = zc;
    angleVial.radius = 4.5 mm;
    module Geometry.Boolean.BooleanDifference seat_1;
    seat_1.target = cut_6.solid; seat_1.tool = levelVial.solid;
    module Geometry.Boolean.BooleanDifference seat_2;
    seat_2.target = seat_1.solid; seat_2.tool = plumbVial.solid;
    module Geometry.Boolean.BooleanDifference seat_3;
    seat_3.target = seat_2.solid; seat_3.tool = angleVial.solid;

    // end caps
    module ToolBox.library.TbBlock capBlockA;
    capBlockA.x = -5 mm; capBlockA.y = -0.6 mm; capBlockA.z = 0 mm;
    capBlockA.sizeX = 5 mm; capBlockA.sizeY = 51.2 mm; capBlockA.sizeZ = 22 mm;
    module Geometry.Operations.FilletEdges capRoundA;
    capRoundA.solid = capBlockA.solid; capRoundA.radius = 2.5 mm; capRoundA.selector = "parallel-x";
    module ToolBox.library.TbBlock capBlockB;
    capBlockB.x = len; capBlockB.y = -0.6 mm; capBlockB.z = 0 mm;
    capBlockB.sizeX = 5 mm; capBlockB.sizeY = 51.2 mm; capBlockB.sizeZ = 22 mm;
    module Geometry.Operations.FilletEdges capRoundB;
    capRoundB.solid = capBlockB.solid; capRoundB.radius = 2.5 mm; capRoundB.selector = "parallel-x";

    module Geometry.Operations.AssignMaterial bodyTagged;
    bodyTagged.solid = seat_3.solid; bodyTagged.material = inputs.bodyMaterial;
    module Geometry.Operations.AssignMaterial capATagged;
    capATagged.solid = capRoundA.solid; capATagged.material = "TPU 95A #1c1d20";
    module Geometry.Operations.AssignMaterial capBTagged;
    capBTagged.solid = capRoundB.solid; capBTagged.material = "TPU 95A #1c1d20";
    module Geometry.Operations.AssignMaterial levelVialTagged;
    levelVialTagged.solid = levelVial.solid; levelVialTagged.material = "PMMA Acrylic #b9ea4eb2";
    module Geometry.Operations.AssignMaterial plumbVialTagged;
    plumbVialTagged.solid = plumbVial.solid; plumbVialTagged.material = "PMMA Acrylic #b9ea4eb2";
    module Geometry.Operations.AssignMaterial angleVialTagged;
    angleVialTagged.solid = angleVial.solid; angleVialTagged.material = "PMMA Acrylic #b9ea4eb2";
  }
}

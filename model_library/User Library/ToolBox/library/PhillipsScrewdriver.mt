MT PhillipsScrewdriver {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "A cross-head (Phillips) screwdriver lying along +X on the plane z = 0. The fluted handle is the one of Screwdriver, in another colour; the shaft is a round rod that ends in a cone, with four flutes ground into the cone to leave the cross (four angled drill cuts). Two bodies: handle and shaft."; }
  methodSignature {
    values configuration;
    output Solid handle source algorithm.driver.handle;
    output Solid shaft source algorithm.shaftTagged.solid;
  }
  configuration {
    parameter Length shaftLength domain [60 mm,300 mm] default 100 mm;
    parameter String handleMaterial default "Cellulose Acetate #c5271f";
  }
  algorithm {
    // the handle, bored 6.5 mm from x = 70 mm; its axis is the line y = 0, z = 16.5 mm
    module ToolBox.library.Screwdriver driver;
    driver.shaftLength = inputs.shaftLength;
    driver.handleMaterial = inputs.handleMaterial;

    let Length zc = 16.5 mm;
    let Length tip = 102 mm + inputs.shaftLength;
    module ToolBox.library.TbRod rod;
    rod.x1 = 70 mm; rod.y1 = 0 mm; rod.z1 = zc;
    rod.x2 = tip - 10 mm; rod.y2 = 0 mm; rod.z2 = zc;
    rod.radius = 3.25 mm;
    module ToolBox.library.TbTaper point;
    point.x1 = tip - 10 mm; point.y1 = 0 mm; point.z1 = zc;
    point.x2 = tip; point.y2 = 0 mm; point.z2 = zc;
    point.radiusStart = 3.25 mm; point.radiusEnd = 0.9 mm;
    module Geometry.Boolean.BooleanUnion pointed;
    pointed.target = rod.solid;
    pointed.tool = point.solid;

    // four flutes between the wings of the cross, each a round cut that follows the cone
    let Length a = 3.7 mm * cos(45 deg);
    let Length b = 1.9 mm * cos(45 deg);
    module ToolBox.library.DrillAcross flute_1;
    flute_1.solid = pointed.solid; flute_1.radius = 1.35 mm;
    flute_1.x1 = tip - 11 mm; flute_1.y1 = a; flute_1.z1 = zc + a;
    flute_1.x2 = tip + 1 mm; flute_1.y2 = b; flute_1.z2 = zc + b;
    module ToolBox.library.DrillAcross flute_2;
    flute_2.solid = flute_1.solid; flute_2.radius = 1.35 mm;
    flute_2.x1 = tip - 11 mm; flute_2.y1 = 0 mm - a; flute_2.z1 = zc + a;
    flute_2.x2 = tip + 1 mm; flute_2.y2 = 0 mm - b; flute_2.z2 = zc + b;
    module ToolBox.library.DrillAcross flute_3;
    flute_3.solid = flute_2.solid; flute_3.radius = 1.35 mm;
    flute_3.x1 = tip - 11 mm; flute_3.y1 = 0 mm - a; flute_3.z1 = zc - a;
    flute_3.x2 = tip + 1 mm; flute_3.y2 = 0 mm - b; flute_3.z2 = zc - b;
    module ToolBox.library.DrillAcross flute_4;
    flute_4.solid = flute_3.solid; flute_4.radius = 1.35 mm;
    flute_4.x1 = tip - 11 mm; flute_4.y1 = a; flute_4.z1 = zc - a;
    flute_4.x2 = tip + 1 mm; flute_4.y2 = b; flute_4.z2 = zc - b;
    module Geometry.Operations.AssignMaterial shaftTagged;
    shaftTagged.solid = flute_4.solid;
    shaftTagged.material = "Stainless Steel";
  }
}

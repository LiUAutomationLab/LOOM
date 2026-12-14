MT UtilityKnife {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "A retractable utility knife lying on its side on the plane z = 0, butt at the origin, nose towards +X: a die-cast body drawn as one outline (lines and a spline for the back), extruded and rounded, a trapezoid blade standing out of the nose, a thumb slide on the back and the screw that holds the two halves. Four bodies: body, blade, slide and screw. The body is cut by the other three."; }
  methodSignature {
    value String bodyMaterial source configuration.bodyMaterial;
    output Solid body source algorithm.bodyTagged.solid;
    output Solid blade source algorithm.bladeTagged.solid;
    output Solid slide source algorithm.slideTagged.solid;
    output Solid screw source algorithm.screwTagged.solid;
  }
  configuration {
    parameter String bodyMaterial default "Zinc Zamak 3 #7d848c";
  }
  algorithm {
    module Geometry.Planes.StandardPlane ground;
    ground.orientation = "XY";
    module Geometry.Sketches.Sketch outline;
    outline.plane = ground.plane;
    outline.entities = [
      "point p0 6mm 0mm",
      "point p1 118mm 0mm",
      "point p2 150mm 3mm",
      "point p3 153mm 8mm",
      "point p4 150mm 22mm",
      "point p5 128mm 30mm",
      "point p6 85mm 32mm",
      "point p7 40mm 30.5mm",
      "point p8 8mm 26mm",
      "point p9 0mm 20mm",
      "point p10 0mm 6mm",
      "line bottom p0 p1",
      "line chin p1 p2",
      "line nose1 p2 p3",
      "line nose2 p3 p4",
      "line brow p4 p5",
      "spline back p5 p6 p7 p8",
      "line butt1 p8 p9",
      "line butt2 p9 p10",
      "line butt3 p10 p0"
    ];
    module Geometry.Solids.ExtrudeClosedProfile slab;
    slab.profile = outline.profile;
    slab.plane = outline.plane;
    slab.distance = 17 mm;
    module Geometry.Operations.FilletEdges rounded;
    rounded.solid = slab.solid; rounded.radius = 2.5 mm; rounded.selector = "top,bottom";

    // blade on the middle plane
    module Geometry.Planes.OffsetPlane middle;
    middle.plane = ground.plane;
    middle.distance = 8.5 mm;
    module Geometry.Sketches.Sketch bladeOutline;
    bladeOutline.plane = middle.plane;
    bladeOutline.entities = [
      "point q0 116mm 5mm",
      "point q1 174mm 5mm",
      "point q2 164mm 21mm",
      "point q3 116mm 21mm",
      "line edge q0 q1",
      "line point q1 q2",
      "line spine q2 q3",
      "line heel q3 q0"
    ];
    module Geometry.Solids.ExtrudeSymmetric bladePlate;
    bladePlate.profile = bladeOutline.profile;
    bladePlate.plane = bladeOutline.plane;
    bladePlate.distance = 0.6 mm;
    module Geometry.Boolean.BooleanDifference slotted;
    slotted.target = rounded.solid; slotted.tool = bladePlate.solid;

    // thumb slide on the back
    module ToolBox.library.TbBlock slideBlock;
    slideBlock.x = 78 mm; slideBlock.y = 28 mm; slideBlock.z = 4.5 mm;
    slideBlock.sizeX = 18 mm; slideBlock.sizeY = 7 mm; slideBlock.sizeZ = 8 mm;
    module Geometry.Operations.FilletEdges slideRound;
    slideRound.solid = slideBlock.solid; slideRound.radius = 1.5 mm; slideRound.selector = "parallel-z";
    module Geometry.Boolean.BooleanDifference slid;
    slid.target = slotted.solid; slid.tool = slideRound.solid;

    // screw head let into the upper side, and three finger grooves pressed beside it
    module ToolBox.library.TbRod screwHead;
    screwHead.x1 = 104 mm; screwHead.y1 = 15 mm; screwHead.z1 = 16 mm;
    screwHead.x2 = 104 mm; screwHead.y2 = 15 mm; screwHead.z2 = 17.6 mm;
    screwHead.radius = 4.5 mm;
    module Geometry.Boolean.BooleanDifference screwed;
    screwed.target = slid.solid; screwed.tool = screwHead.solid;
    module ToolBox.library.TbBlock grooveBlock;
    grooveBlock.x = 20 mm; grooveBlock.y = 7 mm; grooveBlock.z = 16.2 mm;
    grooveBlock.sizeX = 48 mm; grooveBlock.sizeY = 3 mm; grooveBlock.sizeZ = 2 mm;
    module Geometry.Operations.FilletEdges grooveRound;
    grooveRound.solid = grooveBlock.solid; grooveRound.radius = 1.4 mm; grooveRound.selector = "parallel-z";
    module Geometry.Boolean.BooleanDifference grooved_1;
    grooved_1.target = screwed.solid; grooved_1.tool = grooveRound.solid;
    module Geometry.Operations.TranslateSolid groove_2;
    groove_2.solid = grooveRound.solid; groove_2.dy = 6.5 mm;
    module Geometry.Boolean.BooleanDifference grooved_2;
    grooved_2.target = grooved_1.solid; grooved_2.tool = groove_2.solid;
    module Geometry.Operations.TranslateSolid groove_3;
    groove_3.solid = grooveRound.solid; groove_3.dy = 13 mm;
    module Geometry.Boolean.BooleanDifference grooved_3;
    grooved_3.target = grooved_2.solid; grooved_3.tool = groove_3.solid;

    module Geometry.Operations.AssignMaterial bodyTagged;
    bodyTagged.solid = grooved_3.solid; bodyTagged.material = inputs.bodyMaterial;
    module Geometry.Operations.AssignMaterial bladeTagged;
    bladeTagged.solid = bladePlate.solid; bladeTagged.material = "Stainless Steel";
    module Geometry.Operations.AssignMaterial slideTagged;
    slideTagged.solid = slideRound.solid; slideTagged.material = "TPU 95A #1c1d20";
    module Geometry.Operations.AssignMaterial screwTagged;
    screwTagged.solid = screwHead.solid; screwTagged.material = "Steel 4140 #c9cdd2";
  }
}

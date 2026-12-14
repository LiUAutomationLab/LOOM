MT TapeMeasure {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "A 5 m pocket tape measure lying on its side on the plane z = 0, in the corner x >= 0, y >= 0: a case 72 x 68 x 36 mm with a different radius on each corner (Fillet at points) and softened faces, the blade coming out of the mouth with its end hook, a slide lock on the front and a round label on the side. Four bodies: case, blade, lock and label. The case is cut by the other three, so nothing overlaps."; }
  methodSignature {
    value String caseMaterial source configuration.caseMaterial;
    output Solid body source algorithm.caseTagged.solid;
    output Solid blade source algorithm.bladeTagged.solid;
    output Solid lock source algorithm.lockTagged.solid;
    output Solid label source algorithm.labelTagged.solid;
  }
  configuration {
    parameter String caseMaterial default "ABS Plastic #f4c20d";
  }
  algorithm {
    // case: the blade leaves at the bottom front corner (x = 72, y = 0), so that corner is the sharpest
    module ToolBox.library.TbBlock caseBlock;
    caseBlock.sizeX = 72 mm; caseBlock.sizeY = 68 mm; caseBlock.sizeZ = 36 mm;
    module Geometry.Points.PointXYZ edgeBottomFront;
    edgeBottomFront.x = 72 mm;
    edgeBottomFront.y = 0 mm;
    edgeBottomFront.z = 18 mm;
    module Geometry.Points.PointXYZ edgeBottomBack;
    edgeBottomBack.x = 0 mm;
    edgeBottomBack.y = 0 mm;
    edgeBottomBack.z = 18 mm;
    module Geometry.Points.PointXYZ edgeTopFront;
    edgeTopFront.x = 72 mm;
    edgeTopFront.y = 68 mm;
    edgeTopFront.z = 18 mm;
    module Geometry.Points.PointXYZ edgeTopBack;
    edgeTopBack.x = 0 mm;
    edgeTopBack.y = 68 mm;
    edgeTopBack.z = 18 mm;
    module Geometry.Operations.FilletEdges cornersLow;
    cornersLow.solid = caseBlock.solid; cornersLow.radius = 5 mm;
    cornersLow.at = [edgeBottomFront.point, edgeBottomBack.point];
    module Geometry.Operations.FilletEdges cornerFront;
    cornerFront.solid = cornersLow.solid; cornerFront.radius = 22 mm;
    cornerFront.at = [edgeTopFront.point];
    module Geometry.Operations.FilletEdges cornerBack;
    cornerBack.solid = cornerFront.solid; cornerBack.radius = 14 mm;
    cornerBack.at = [edgeTopBack.point];
    module Geometry.Operations.FilletEdges caseSoft;
    caseSoft.solid = cornerBack.solid; caseSoft.radius = 3 mm; caseSoft.selector = "top,bottom";

    // blade: a thin strip standing on edge, with the hook riveted across its end
    module ToolBox.library.TbBlock strip;
    strip.x = 50 mm; strip.y = 3 mm; strip.z = 5.5 mm;
    strip.sizeX = 42 mm; strip.sizeY = 0.5 mm; strip.sizeZ = 25 mm;
    module ToolBox.library.AddBlock hooked;
    hooked.solid = strip.solid;
    hooked.x = 91.5 mm; hooked.y = -7 mm; hooked.z = 8 mm;
    hooked.sizeX = 1 mm; hooked.sizeY = 10.4 mm; hooked.sizeZ = 20 mm;
    module ToolBox.library.AddBlock hookTab;
    hookTab.solid = hooked.solid;
    hookTab.x = 78 mm; hookTab.y = 3.4 mm; hookTab.z = 12 mm;
    hookTab.sizeX = 14 mm; hookTab.sizeY = 0.9 mm; hookTab.sizeZ = 12 mm;
    module Geometry.Boolean.BooleanDifference caseMouth;
    caseMouth.target = caseSoft.solid; caseMouth.tool = hookTab.solid;

    // slide lock on the front
    module ToolBox.library.TbBlock lockBlock;
    lockBlock.x = 66 mm; lockBlock.y = 20 mm; lockBlock.z = 10 mm;
    lockBlock.sizeX = 9 mm; lockBlock.sizeY = 20 mm; lockBlock.sizeZ = 16 mm;
    module Geometry.Operations.FilletEdges lockRound;
    lockRound.solid = lockBlock.solid; lockRound.radius = 2 mm; lockRound.selector = "parallel-x";
    module Geometry.Boolean.BooleanDifference caseLock;
    caseLock.target = caseMouth.solid; caseLock.tool = lockRound.solid;

    // label: a disc let into the upper side
    module ToolBox.library.TbRod disc;
    disc.x1 = 34 mm; disc.y1 = 32 mm; disc.z1 = 35.2 mm;
    disc.x2 = 34 mm; disc.y2 = 32 mm; disc.z2 = 36.6 mm;
    disc.radius = 19 mm;
    module Geometry.Boolean.BooleanDifference caseDone;
    caseDone.target = caseLock.solid; caseDone.tool = disc.solid;

    module Geometry.Operations.AssignMaterial caseTagged;
    caseTagged.solid = caseDone.solid; caseTagged.material = inputs.caseMaterial;
    module Geometry.Operations.AssignMaterial bladeTagged;
    bladeTagged.solid = hookTab.solid; bladeTagged.material = "Steel 1045 #f6e27a";
    module Geometry.Operations.AssignMaterial lockTagged;
    lockTagged.solid = lockRound.solid; lockTagged.material = "TPU 95A #1c1d20";
    module Geometry.Operations.AssignMaterial labelTagged;
    labelTagged.solid = disc.solid; labelTagged.material = "Steel 4140 #26282b";
  }
}

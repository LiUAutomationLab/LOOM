// expected volume: 43083.5 mm3
// Volume = plate 80*40*10 - pi*6^2*10 (bore) + shaft pi*6^2*60 + 2 collars pi*(12^2 - 6^2)*8
//        = 30869.0 + 6785.8 + 2*2714.3 = 43083.5 mm3 (the parts touch and do not overlap, so the sum is the assembly's volume).
// expected box: -40 -20 -25 40 20 35 mm
MT ShaftSupport {
  descriptor { role Assembly; usage Template; }
  naturalLanguage { summary "Skill example (assembly-drawings): a shaft through a support plate, held by two equal collars, one each side of the plate. The plate is the base; the shaft and the collars are drawn at their own origins and placed on the plate's bore by rigid joints. Each output is one component of the parts list (the two collars are one line, quantity 2), each part carries a part number and a material, so a drawing of it gets its bill of materials, balloons and interface table from the model."; }
  // the outputs are the assembly's components, in the order they are put together: they are the drawing's BOM lines and balloon numbers
  methodSignature {
    values configuration;
    output Solid plate source algorithm.plate.solid;
    output Solid shaft source algorithm.shaftInBore.solid;
    output Solid upperCollar source algorithm.upperCollarOnPlate.solid;
    output Solid lowerCollar source algorithm.lowerCollarUnderPlate.solid;
  }
  configuration {
    parameter Length thickness domain [6 mm,20 mm] default 10 mm;
    parameter Length shaftDiameter domain [8 mm,16 mm] default 12 mm;
    parameter Length shaftLength domain [40 mm,100 mm] default 60 mm;
    parameter Length shaftBelow domain [10 mm,40 mm] default 25 mm;
    parameter Length collarWidth domain [4 mm,12 mm] default 8 mm;
  }
  algorithm {
    module Geometry.Planes.StandardPlane top;
    top.orientation = "XY";

    // part 1, the base: the support plate with the bore the shaft runs in (nothing moves it)
    module Geometry.Sketches.Sketch plateOutline;
    plateOutline.plane = top.plane;
    plateOutline.entities = ["rectangle edge centre O 80mm 40mm", "circle bore O 6mm", "dim diameter bore #0"];
    plateOutline.dimensions = [inputs.shaftDiameter];
    module Geometry.Solids.ExtrudeClosedProfile plateBody;
    plateBody.profile = plateOutline.profile; plateBody.plane = plateOutline.plane; plateBody.distance = inputs.thickness;
    module Geometry.Operations.AssignMaterial plateSteel;
    plateSteel.solid = plateBody.solid; plateSteel.material = "Steel";
    module Geometry.Operations.SetProperty plate;
    plate.solid = plateSteel.solid; plate.name = "Part number"; plate.value = "SS-01";

    // part 2: the shaft, drawn at its own origin (its lower end at z = 0, its axis up)
    module Geometry.Sketches.Sketch shaftSection;
    shaftSection.plane = top.plane;
    shaftSection.entities = ["circle rod O 6mm", "dim diameter rod #0"];
    shaftSection.dimensions = [inputs.shaftDiameter];
    module Geometry.Solids.ExtrudeClosedProfile shaftBody;
    shaftBody.profile = shaftSection.profile; shaftBody.plane = shaftSection.plane; shaftBody.distance = inputs.shaftLength;
    module Geometry.Operations.AssignMaterial shaftSteel;
    shaftSteel.solid = shaftBody.solid; shaftSteel.material = "Steel";
    module Geometry.Operations.SetProperty shaft;
    shaft.solid = shaftSteel.solid; shaft.name = "Part number"; shaft.value = "SS-02";

    // part 3, used twice: the collar, drawn at its own origin (its lower face at z = 0, its axis up)
    module Geometry.Sketches.Sketch collarSection;
    collarSection.plane = top.plane;
    collarSection.entities = ["circle rim O 12mm", "circle bore O 6mm", "dim diameter bore #0"];
    collarSection.dimensions = [inputs.shaftDiameter];
    module Geometry.Solids.ExtrudeClosedProfile collarBody;
    collarBody.profile = collarSection.profile; collarBody.plane = collarSection.plane; collarBody.distance = inputs.collarWidth;
    module Geometry.Operations.AssignMaterial collarBrass;
    collarBrass.solid = collarBody.solid; collarBrass.material = "Brass";
    module Geometry.Operations.SetProperty collar;
    collar.solid = collarBrass.solid; collar.name = "Part number"; collar.value = "SS-03";

    // the frames the plate gives on its bore axis (they move with the plate): the bore's bottom and top; each part's own origin
    module Geometry.Points.PointXYZ partOrigin;
    partOrigin.x = 0 mm; partOrigin.y = 0 mm; partOrigin.z = 0 mm;
    module Geometry.Points.PointXYZ plateTop;
    plateTop.x = 0 mm; plateTop.y = 0 mm; plateTop.z = inputs.thickness;
    module Geometry.Joints.JointOrigin boreBottom;
    boreBottom.solid = plate.solid; boreBottom.at = partOrigin.point; boreBottom.name = "boreBottom";
    module Geometry.Joints.JointOrigin boreTop;
    boreTop.solid = plate.solid; boreTop.at = plateTop.point; boreTop.name = "boreTop";

    // the mates, onto the plate's frames: the shaft down the bore (its lower end shaftBelow under the plate), a collar on each face
    module Geometry.Joints.RigidJoint shaftInBore;
    shaftInBore.solid = shaft.solid; shaftInBore.parent = boreBottom.solid;
    shaftInBore.fromPoint = partOrigin.point; shaftInBore.toPoint = boreBottom.point; shaftInBore.offset = -inputs.shaftBelow;
    module Geometry.Joints.RigidJoint upperCollarOnPlate;
    upperCollarOnPlate.solid = collar.solid; upperCollarOnPlate.parent = boreTop.solid;
    upperCollarOnPlate.fromPoint = partOrigin.point; upperCollarOnPlate.toPoint = boreTop.point;
    module Geometry.Joints.RigidJoint lowerCollarUnderPlate;
    lowerCollarUnderPlate.solid = collar.solid; lowerCollarUnderPlate.parent = boreBottom.solid;
    lowerCollarUnderPlate.fromPoint = partOrigin.point; lowerCollarUnderPlate.toPoint = boreBottom.point; lowerCollarUnderPlate.toNz = -1;
  }
}

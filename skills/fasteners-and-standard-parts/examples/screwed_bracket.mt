// expected volume: 45880.6 mm3
// Volume = block 60*30*20 - 2 tapped holes (M6 bore at the 6H minor diameter D1 4.917: pi*2.4587^2*16 + 118 deg point cone pi*2.4587^2*1.477/3 = 313.2 each) = 35373.5
//        + plate 50*30*6 - 2*pi*3.3^2*6 = 8589.5 + 2 screws M6x20 (head pi*5^2*6 - hex socket s5 3.6 deep 77.9 + shank pi*3^2*20 = 958.8) = 45880.6 mm3.
// Screw length: plate 6 + engagement 2 d (12) in aluminium = 18 -> standard 20, so 14 mm (2.3 d) of thread holds it; the thread goes 16 deep, past the tip.
MT ScrewedBracket {
  descriptor { usage Template; }
  naturalLanguage { summary "Skill example (fasteners-and-standard-parts): a steel clamp plate held to an aluminium block by two M6 socket head cap screws in blind tapped holes. Thread engagement in aluminium is 1.5 to 2 d, so the screw length is the plate thickness plus about 2 d, rounded to a standard length; the tapped hole is threaded deeper than the screw tip reaches. The screw centres are one sketch of points; one tapped hole series in the block, one clearance hole series in the plate, one screw series: no copies, no mates."; }
  methodSignature {
    values configuration;
    output List<Solid> block source algorithm.blockPart.parts;
    output Solid plate source algorithm.plateOnBlock.solid;
    output List<Solid> screws source algorithm.screws.parts;
  }
  configuration {
    parameter Length blockLength domain [0.02 m,1 m] default 60 mm;
    parameter Length blockWidth domain [0.01 m,1 m] default 30 mm;
    parameter Length blockHeight domain [0.01 m,0.5 m] default 20 mm;
    parameter Length plateLength domain [0.02 m,1 m] default 50 mm;
    parameter Length plateThickness domain [0.002 m,0.05 m] default 6 mm;
    parameter Length screwSpacing domain [0.01 m,1 m] default 36 mm;
    parameter Length screwLength domain [0.006 m,0.2 m] default 20 mm;
    parameter Length threadDepth domain [0.003 m,0.1 m] default 16 mm;
  }
  algorithm {
    module Geometry.Planes.StandardPlane footprint;
    footprint.orientation = "XY";

    // Screw centres: one sketch of points, dimensioned from the origin (each part's origin is the centre of its underside)
    module Geometry.Sketches.Sketch screwCentres;
    screwCentres.plane = footprint.plane;
    screwCentres.entities = ["point s1 18mm 0", "point s2 -18mm 0", "dim dx O s1 #0", "dim dx s2 O #0", "horizontal O s1", "horizontal O s2"];
    screwCentres.dimensions = [inputs.screwSpacing / 2];
    module Geometry.Sketches.SketchPoints screwPoints;
    screwPoints.plane = screwCentres.plane;

    // Part 1, the aluminium block: blind M6 tapped holes from its top face, threaded 16 mm deep (the screw reaches 14 mm)
    module Geometry.Sketches.Sketch blockOutline;
    blockOutline.plane = footprint.plane;
    blockOutline.entities = ["rectangle edge centre O #0 #1"];
    blockOutline.dimensions = [inputs.blockLength, inputs.blockWidth];
    module Geometry.Solids.ExtrudeClosedProfile blockBody;
    blockBody.profile = blockOutline.profile; blockBody.plane = blockOutline.plane; blockBody.distance = inputs.blockHeight;
    module Geometry.Points.MovePoints blockTop;
    blockTop.points = screwPoints.points; blockTop.dz = inputs.blockHeight;
    module Geometry.Hardware.IsoTappedHoleSeries block;
    block.solid = blockBody.solid; block.at = blockTop.points; block.size = "M6"; block.depth = inputs.threadDepth; block.point = "118";
    module Geometry.Operations.AssignMaterial blockAluminium;
    blockAluminium.solid = block.solid; blockAluminium.material = "Aluminium 6061";   // fasteners.fit then asks for 1.5 d of thread

    // Part 2, the clamp plate at its own origin: M6 clearance holes, normal fit (6.6 mm)
    module Geometry.Sketches.Sketch plateOutline;
    plateOutline.plane = footprint.plane;
    plateOutline.entities = ["rectangle edge centre O #0 #1"];
    plateOutline.dimensions = [inputs.plateLength, inputs.blockWidth];
    module Geometry.Solids.ExtrudeClosedProfile plateBody;
    plateBody.profile = plateOutline.profile; plateBody.plane = plateOutline.plane; plateBody.distance = inputs.plateThickness;
    module Geometry.Hardware.IsoHoleSeries plate;
    plate.solid = plateBody.solid; plate.at = screwPoints.points; plate.size = "M6"; plate.kind = "simple"; plate.fit = "normal";

    // The parts, named as components: the block is the grounded base, the plate is mated onto it
    module Geometry.Assembly.Component blockPart;
    blockPart.solids = [blockAluminium.solid]; blockPart.name = "Block"; blockPart.grounded = true;
    module Geometry.Assembly.Component platePart;
    platePart.solids = [plate.solid]; platePart.name = "Plate";
    // the block gives its top face as a frame; the plate's underside (its own origin) is its frame; one joint puts one on the other
    module Geometry.Points.PointXYZ blockTopCentre;
    blockTopCentre.x = 0 m; blockTopCentre.y = 0 m; blockTopCentre.z = inputs.blockHeight;
    module Geometry.Joints.JointOrigin blockFrame;
    blockFrame.solid = blockPart.parts[0]; blockFrame.at = blockTopCentre.point; blockFrame.name = "top";
    module Geometry.Points.PointXYZ partOrigin;
    partOrigin.x = 0 m; partOrigin.y = 0 m; partOrigin.z = 0 m;
    module Geometry.Joints.JointOrigin plateFrame;
    plateFrame.solid = platePart.parts[0]; plateFrame.at = partOrigin.point; plateFrame.name = "underside";
    module Geometry.Joints.OriginJoint plateOnBlock;
    plateOnBlock.solid = plateFrame.solid; plateOnBlock.origin = "underside"; plateOnBlock.parent = blockFrame.solid; plateOnBlock.parentOrigin = "top";

    // Screws: one series, heads on the plate's top face, shanks pointing down into the tapped holes
    module Geometry.Points.MovePoints plateTop;
    plateTop.points = screwPoints.points; plateTop.dz = inputs.blockHeight + inputs.plateThickness;
    module Geometry.Hardware.IsoFastenerSeries screws;
    screws.at = plateTop.points; screws.part = "screw"; screws.size = "M6"; screws.length = inputs.screwLength; screws.dz = -1 mm;
  }
}

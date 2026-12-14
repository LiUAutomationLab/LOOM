MT WoodChisel {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "A 20 mm bevel-edge wood chisel lying along +X, resting on the belly of its handle on the plane z = 0, flat side down: a turned beech handle (Revolve of a spline section), a brass ferrule, and one steel part made of the tang, a shoulder, a tapered neck and the blade. The blade has its two long edges bevelled (Chamfer at points) and the cutting edge ground at 25 degrees (Trim by an inclined plane). Three bodies: handle, ferrule and blade. 225 mm long."; }
  methodSignature {
    values configuration;
    output Solid handle source algorithm.handleTagged.solid;
    output Solid ferrule source algorithm.ferruleTagged.solid;
    output Solid blade source algorithm.bladeTagged.solid;
  }
  configuration {
    parameter Length width domain [8 mm,26 mm] default 20 mm;
    parameter String handleMaterial default "Beech";
  }
  algorithm {
    // the axis of the tool is the line y = 0, z = zc
    let Length zc = 15.05 mm;
    let Length half = inputs.width / 2;
    module Geometry.Planes.StandardPlane ground;
    ground.orientation = "XY";
    module Geometry.Planes.OffsetPlane axisPlane;
    axisPlane.plane = ground.plane;
    axisPlane.distance = zc;

    // handle: a domed striking end, a belly, a waist and a seat for the ferrule
    module Geometry.Sketches.Sketch handleSection;
    handleSection.plane = axisPlane.plane;
    handleSection.entities = [
      "point a0 0mm 0mm",
      "point a1 0.6mm 6.5mm",
      "point a2 4mm 11.5mm",
      "point a3 16mm 14.2mm",
      "point a4 40mm 15mm",
      "point a5 64mm 13.8mm",
      "point a6 84mm 11.2mm",
      "point a7 96mm 9.5mm",
      "point a8 100mm 8mm",
      "point a9 112mm 8mm",
      "point a10 112mm 0mm",
      "spline grip a0 a1 a2 a3 a4 a5 a6 a7",
      "line step a7 a8",
      "line seat a8 a9",
      "line front a9 a10",
      "line centre a10 a0",
      "axis spin a0 a10"
    ];
    module Geometry.Solids.RevolveProfile handleTurned;
    handleTurned.profile = handleSection.profile;
    handleTurned.axis = handleSection.axis;

    // steel: tang inside the handle, shoulder against it, neck, blade
    module ToolBox.library.TbRod tang;
    tang.x1 = 82 mm; tang.y1 = 0 mm; tang.z1 = zc;
    tang.x2 = 113 mm; tang.y2 = 0 mm; tang.z2 = zc;
    tang.radius = 3 mm;
    module ToolBox.library.TbRod shoulder;
    shoulder.x1 = 112 mm; shoulder.y1 = 0 mm; shoulder.z1 = zc;
    shoulder.x2 = 115.5 mm; shoulder.y2 = 0 mm; shoulder.z2 = zc;
    shoulder.radius = 9 mm;
    module Geometry.Operations.ChamferEdges shoulderEased;
    shoulderEased.solid = shoulder.solid; shoulderEased.distance = 1 mm; shoulderEased.selector = "circular";
    module ToolBox.library.TbTaper neck;
    neck.x1 = 115 mm; neck.y1 = 0 mm; neck.z1 = zc;
    neck.x2 = 150 mm; neck.y2 = 0 mm; neck.z2 = zc;
    neck.radiusStart = 6.5 mm; neck.radiusEnd = 3.2 mm;
    module ToolBox.library.TbBlock bladeBlock;
    bladeBlock.x = 138 mm; bladeBlock.y = 0 mm - half; bladeBlock.z = zc - 2 mm;
    bladeBlock.sizeX = 87 mm; bladeBlock.sizeY = inputs.width; bladeBlock.sizeZ = 4 mm;
    module Geometry.Points.PointXYZ edgeA;
    edgeA.x = 180 mm;
    edgeA.y = half;
    edgeA.z = zc + 2 mm;
    module Geometry.Points.PointXYZ edgeB;
    edgeB.x = 180 mm;
    edgeB.y = 0 mm - half;
    edgeB.z = zc + 2 mm;
    module Geometry.Operations.ChamferEdges bladeBevelled;
    bladeBevelled.solid = bladeBlock.solid; bladeBevelled.distance = 1.6 mm;
    bladeBevelled.at = [edgeA.point, edgeB.point];
    module Geometry.Points.PointXYZ edgePoint;
    edgePoint.x = 225 mm;
    edgePoint.y = 0 mm;
    edgePoint.z = zc - 2 mm;
    module Geometry.Planes.PlaneThroughPointNormal grindPlane;
    grindPlane.point = edgePoint.point;
    grindPlane.nx = 0.4226; grindPlane.ny = 0; grindPlane.nz = 0.9063;
    module Geometry.Operations.TrimByPlane bladeGround;
    bladeGround.solid = bladeBevelled.solid;
    bladeGround.plane = grindPlane.plane;
    bladeGround.keep = "below";
    module Geometry.Boolean.BooleanUnion steel_1;
    steel_1.target = tang.solid; steel_1.tool = shoulderEased.solid;
    module Geometry.Boolean.BooleanUnion steel_2;
    steel_2.target = steel_1.solid; steel_2.tool = neck.solid;
    module Geometry.Boolean.BooleanUnion steel_3;
    steel_3.target = steel_2.solid; steel_3.tool = bladeGround.solid;

    // ferrule: a ring over the seat of the handle
    module ToolBox.library.TbRod ferruleBlank;
    ferruleBlank.x1 = 100 mm; ferruleBlank.y1 = 0 mm; ferruleBlank.z1 = zc;
    ferruleBlank.x2 = 112 mm; ferruleBlank.y2 = 0 mm; ferruleBlank.z2 = zc;
    ferruleBlank.radius = 9.5 mm;
    module Geometry.Boolean.BooleanDifference ferruleRing;
    ferruleRing.target = ferruleBlank.solid; ferruleRing.tool = handleTurned.solid;
    module Geometry.Boolean.BooleanDifference handleBored;
    handleBored.target = handleTurned.solid; handleBored.tool = tang.solid;

    module Geometry.Operations.AssignMaterial handleTagged;
    handleTagged.solid = handleBored.solid; handleTagged.material = inputs.handleMaterial;
    module Geometry.Operations.AssignMaterial ferruleTagged;
    ferruleTagged.solid = ferruleRing.solid; ferruleTagged.material = "Brass";
    module Geometry.Operations.AssignMaterial bladeTagged;
    bladeTagged.solid = steel_3.solid; bladeTagged.material = "Steel 4140 #c9cdd2";
  }
}

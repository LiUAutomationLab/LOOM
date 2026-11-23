MT MountingPlate {
  descriptor { usage Template; }
  naturalLanguage { summary "Two real clearance holes in a pedestal mounting plate; bolt threads and fastening analysis are outside this demonstrator."; }
  methodSignature {
    input Point center source configuration.center;
    input Length baseTop source configuration.baseTop;
    output Solid solid source algorithm.solid;
  }
  configuration {
    parameter Point center required;
    parameter Length baseTop default 30 mm;
  }
  algorithm {
    let List<Length> p = inputs.center.coordinates;
    module Geometry.Solids.BoxSolid plate;
    plate.minimum = {coordinates: [p[0] - 55 mm,p[1] - 45 mm,inputs.baseTop]};
    plate.maximum = {coordinates: [p[0] + 55 mm,p[1] + 45 mm,inputs.baseTop + 12 mm]};
    let List<Solid> stages = [plate.solid];
    for each side in [-1,1] {
      let Solid previous = stages[count(stages) - 1];
      module Geometry.Solids.Cylinder hole;
      hole.axis = {startPoint: {coordinates: [p[0] + side * 40 mm,p[1],inputs.baseTop - 1 mm]},endPoint: {coordinates: [p[0] + side * 40 mm,p[1],inputs.baseTop + 13 mm]}};
      hole.radius = 5 mm;
      module Geometry.Boolean.BooleanDifference cut;
      cut.target = previous; cut.tool = hole.solid;
      append cut.solid to stages;
    }
    let Solid solid = stages[2];
  }
}

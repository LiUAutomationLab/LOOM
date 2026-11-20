MT DrilledFlange {
  descriptor { usage Template; }
  naturalLanguage { summary "Annular flange with an explicit ordered bolt pattern. Hole cylinders represent clearance/tap envelopes, not helical threads."; }
  methodSignature {
    input Length outerRadius source configuration.outerRadius;
    input Length innerRadius source configuration.innerRadius;
    input Length start source configuration.start;
    input Length end source configuration.end;
    input Length boltRadius source configuration.boltRadius;
    input Length holeRadius source configuration.holeRadius;
    input Integer holeCount source configuration.holeCount;
    input Angle phase source configuration.phase;
    output Solid solid source algorithm.solid;
  }
  configuration {
    parameter Length outerRadius required;
    parameter Length innerRadius required;
    parameter Length start default 0 m;
    parameter Length end default 0.01 m;
    parameter Length boltRadius required;
    parameter Length holeRadius required;
    parameter Integer holeCount default 6;
    parameter Angle phase default 0 deg;
  }
  algorithm {
    check inputs.innerRadius > 0 m and inputs.outerRadius > inputs.innerRadius;
    check inputs.holeCount == 0 or (inputs.holeCount >= 3 and inputs.holeCount <= 32);
    check inputs.holeCount == 0 or (inputs.boltRadius - inputs.holeRadius > inputs.innerRadius and inputs.boltRadius + inputs.holeRadius < inputs.outerRadius);
    module Geometry.Solids.CylinderAlongZ outside;
    outside.radius = inputs.outerRadius; outside.start = inputs.start; outside.end = inputs.end;
    module Geometry.Solids.CylinderAlongZ bore;
    bore.radius = inputs.innerRadius; bore.start = inputs.start - 0.0001 m; bore.end = inputs.end + 0.0001 m;
    module Geometry.Boolean.BooleanDifference hollow;
    hollow.target = outside.solid; hollow.tool = bore.solid;
    let List<Solid> stages = [hollow.solid];
    for each i in range(inputs.holeCount) {
      let Solid previous = stages[count(stages) - 1];
      let Angle angle = inputs.phase + i * 360 deg / inputs.holeCount;
      let Length x = inputs.boltRadius * cos(angle);
      let Length y = inputs.boltRadius * sin(angle);
      module Geometry.Solids.Cylinder hole;
      hole.axis = {startPoint: {coordinates: [x,y,inputs.start - 0.0001 m]},endPoint: {coordinates: [x,y,inputs.end + 0.0001 m]}};
      hole.radius = inputs.holeRadius;
      module Geometry.Boolean.BooleanDifference cut;
      cut.target = previous; cut.tool = hole.solid;
      append cut.solid to stages;
    }
    let Solid solid = stages[count(stages) - 1];
  }
}

MT HollowElbowBetween {
  descriptor { usage Template; }
  naturalLanguage { summary "A hollow rounded elbow constructed by joining outer cylinders and a sphere, then subtracting one connected bore. Junctions have finite overlap."; }
  methodSignature {
    input Point first source configuration.first;
    input Point middle source configuration.middle;
    input Point last source configuration.last;
    input Length radius source configuration.radius;
    input Length wall source configuration.wall;
    output Solid solid source algorithm.hollow.solid;
  }
  configuration {
    parameter Point first required;
    parameter Point middle required;
    parameter Point last required;
    parameter Length radius default 0.03 m;
    parameter Length wall default 6 mm;
  }
  algorithm {
    check inputs.radius > inputs.wall and inputs.wall > 0 m;
    module Geometry.Solids.Cylinder first;
    first.axis = {startPoint: inputs.first,endPoint: inputs.middle}; first.radius = inputs.radius;
    module Geometry.Solids.Cylinder last;
    last.axis = {startPoint: inputs.middle,endPoint: inputs.last}; last.radius = inputs.radius;
    module Geometry.Solids.Sphere elbow;
    elbow.center = inputs.middle; elbow.radius = inputs.radius + inputs.wall / 2;
    module Geometry.Boolean.BooleanUnion joinedFirst;
    joinedFirst.target = first.solid; joinedFirst.tool = elbow.solid;
    module Geometry.Boolean.BooleanUnion outside;
    outside.target = joinedFirst.solid; outside.tool = last.solid;
    module Geometry.Solids.Cylinder firstBore;
    firstBore.axis = {startPoint: inputs.first,endPoint: inputs.middle}; firstBore.radius = inputs.radius - inputs.wall;
    module Geometry.Solids.Cylinder lastBore;
    lastBore.axis = {startPoint: inputs.middle,endPoint: inputs.last}; lastBore.radius = inputs.radius - inputs.wall;
    module Geometry.Solids.Sphere elbowBore;
    elbowBore.center = inputs.middle; elbowBore.radius = inputs.radius - inputs.wall;
    module Geometry.Boolean.BooleanUnion boreFirst;
    boreFirst.target = firstBore.solid; boreFirst.tool = elbowBore.solid;
    module Geometry.Boolean.BooleanUnion bore;
    bore.target = boreFirst.solid; bore.tool = lastBore.solid;
    module Geometry.Boolean.BooleanDifference hollow;
    hollow.target = outside.solid; hollow.tool = bore.solid;
  }
}

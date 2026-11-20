MT CylinderAlongZ {
  descriptor { usage Template; }
  naturalLanguage { summary "Place a native cylinder on a caller-supplied local Z interval."; }
  methodSignature {
    input Length radius source configuration.radius;
    input Length start source configuration.start;
    input Length end source configuration.end;
    output Solid solid source algorithm.cylinder.solid;
  }
  configuration {
    parameter Length radius required;
    parameter Length start default 0 m;
    parameter Length end default 0.1 m;
  }
  algorithm {
    check inputs.end > inputs.start;
    module Geometry.Solids.Cylinder cylinder;
    cylinder.axis = {startPoint: {coordinates: [0 m,0 m,inputs.start]}, endPoint: {coordinates: [0 m,0 m,inputs.end]}};
    cylinder.radius = inputs.radius;
  }
}

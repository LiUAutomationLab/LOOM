MT SpheresAtPoints {
  descriptor {
    version "0.13"; usage Template;
  }
  naturalLanguage { summary "Actual native Sphere MT calls at ordered centers, with one explicitly shared physical radius."; }
  methodSignature {
    value List<Point> centers source configuration.centers;
    value Length radius source configuration.radius;
    output List<Solid> solids source algorithm.solids;
  }
  configuration {
    parameter List<Point> centers required;
    parameter Length radius default 0.08 m;
  }
  algorithm {
    let List<Solid> solids = [];
    for each center in inputs.centers {

      module Geometry.Solids.Sphere sphere;


      sphere.center = center;
      sphere.radius = inputs.radius;

      append sphere.solid to solids;
    }
  }
}


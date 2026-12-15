MT SpheresAtPoints {
  descriptor {
    version "0.13"; usage Template;
  }
  about { summary "Actual native Sphere MT calls at ordered centers, with one explicitly shared physical radius."; useWhen "Use it to create multiple spheres at a list of points, all sharing one radius."; }
  outputs {
    output List<Solid> solids source steps.solids;
  }
  parameters {
    parameter List<Point> centers required;
    parameter Length radius default 0.08 m;
  }
  steps {
    let List<Solid> solids = [];
    for each center in inputs.centers {

      module Geometry.Solids.Sphere sphere;


      sphere.center = center;
      sphere.radius = inputs.radius;

      append sphere.solid to solids;
    }
  }
}


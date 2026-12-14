MT RectangularTrim {
  descriptor { usage Template; }
  naturalLanguage { summary "Native rectangular bezel around one XZ aperture."; }
  methodSignature {
    input List<Length> opening source configuration.opening;
    input Length front source configuration.front;
    input Length depth source configuration.depth;
    input Length border source configuration.border;
    output Solid solid source algorithm.ring.solid;
  }
  configuration {
    parameter List<Length> opening default [70 mm,1100 mm,930 mm,1600 mm];
    parameter Length front default -25 mm;
    parameter Length depth default 50 mm;
    parameter Length border default 15 mm;
  }
  algorithm {
    let List<Length> q = inputs.opening;
    check count(q) == 4 and inputs.border > 0 m;
    module Geometry.Solids.BoxSolid outer;
    outer.minimum = {coordinates:[q[0]-inputs.border,inputs.front,q[1]-inputs.border]};
    outer.maximum = {coordinates:[q[2]+inputs.border,inputs.front+inputs.depth,q[3]+inputs.border]};
    module Geometry.Solids.BoxSolid inner;
    inner.minimum = {coordinates:[q[0],inputs.front-1 mm,q[1]]};
    inner.maximum = {coordinates:[q[2],inputs.front+inputs.depth+1 mm,q[3]]};
    module Geometry.Boolean.BooleanDifference ring;
    ring.target = outer.solid; ring.tool = inner.solid;
  }
}

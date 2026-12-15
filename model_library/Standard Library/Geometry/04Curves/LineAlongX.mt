MT LineAlongX {
  descriptor {
    version "0.13"; usage Template;
  }
  about { summary "Reusable straight baseline constructor along world X, composed entirely from PointXYZ and TwoPointLine."; useWhen "Use it to create a straight line parallel to the world X-axis from a specific origin and length."; }
  outputs {
    output Line line source steps.baseline.line;
  }
  parameters {
    parameter Length originX default 0 m;
    parameter Length originY default 0 m;
    parameter Length originZ default 0 m;
    parameter Length length default 8 m;
  }

  steps {
    module Geometry.Points.PointXYZ start;
    module Geometry.Points.PointXYZ end;
    module Geometry.Curves.TwoPointLine baseline;

    start.x = inputs.originX;
    start.y = inputs.originY;
    start.z = inputs.originZ;
    end.x = inputs.originX + inputs.length;
    end.y = inputs.originY;
    end.z = inputs.originZ;
    baseline.startPoint = steps.start.point;
    baseline.endPoint = steps.end.point;
  }
}


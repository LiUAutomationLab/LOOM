MT LineAlongX {
  descriptor {
    version "0.13"; usage Template;
  }
  naturalLanguage { summary "Reusable straight baseline constructor along world X, composed entirely from PointXYZ and TwoPointLine."; }
  methodSignature {
    input Length originX source configuration.originX;
    input Length originY source configuration.originY;
    input Length originZ source configuration.originZ;
    input Length length source configuration.length;
    output Line line source algorithm.baseline.line;
  }
  configuration {
    parameter Length originX default 0 m;
    parameter Length originY default 0 m;
    parameter Length originZ default 0 m;
    parameter Length length default 8 m;
  }

  algorithm {
    module Geometry.Points.PointXYZ start;
    module Geometry.Points.PointXYZ end;
    module Geometry.Curves.TwoPointLine baseline;

    start.x = inputs.originX;
    start.y = inputs.originY;
    start.z = inputs.originZ;
    end.x = inputs.originX + inputs.length;
    end.y = inputs.originY;
    end.z = inputs.originZ;
    baseline.startPoint = algorithm.start.point;
    baseline.endPoint = algorithm.end.point;
  }
}


MT NamedOutputExample {
  descriptor { version "0.4"; usage Instance; }
  naturalLanguage { summary "Two reusable point pairs; named outputs connect independently and survive MT save/reload."; }
  configuration {
    parameter Length spacing domain [0.001 m, 100 m] default 2 m;
    parameter Length gap domain [0.001 m, 100 m] default 3 m;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module old.PortBenchmarks.library.PointPair pairA { x = 0 m; spacing = configuration.spacing; };
    module old.PortBenchmarks.library.PointPair pairB { x = configuration.spacing + configuration.gap; spacing = configuration.spacing; };
    module Geometry.Curves.TwoPointLine bridge { startPoint = geometry.pairA.far; endPoint = geometry.pairB.near; };
    module Geometry.Curves.TwoPointLine samePair { startPoint = geometry.pairA.near; endPoint = geometry.pairA.far; };
    module Geometry.Assembly.GeometryGroup assembly { members = [geometry.pairA.axis, geometry.pairB.axis, geometry.bridge, geometry.samePair]; };
  }
}

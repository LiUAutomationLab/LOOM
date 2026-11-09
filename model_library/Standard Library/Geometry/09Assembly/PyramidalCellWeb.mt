MT PyramidalCellWeb {
  descriptor { usage Template; }
  naturalLanguage { summary "Four explicit straight web members from one lower node to the upper cell corners, ordered 00,10,01,11."; }
  methodSignature {
    input Point lower source configuration.lower;
    input Point corner00 source configuration.corner00;
    input Point corner10 source configuration.corner10;
    input Point corner01 source configuration.corner01;
    input Point corner11 source configuration.corner11;
    output List<Line> lines source algorithm.lines;
  }
  configuration {
    parameter Point lower required;
    parameter Point corner00 required;
    parameter Point corner10 required;
    parameter Point corner01 required;
    parameter Point corner11 required;
  }
  algorithm {
    module Geometry.Curves.TwoPointLine a;
    module Geometry.Curves.TwoPointLine b;
    module Geometry.Curves.TwoPointLine c;
    module Geometry.Curves.TwoPointLine d;
    a.startPoint = inputs.lower; a.endPoint = inputs.corner00;
    b.startPoint = inputs.lower; b.endPoint = inputs.corner10;
    c.startPoint = inputs.lower; c.endPoint = inputs.corner01;
    d.startPoint = inputs.lower; d.endPoint = inputs.corner11;
    let List<Line> lines = [a.line,b.line,c.line,d.line];
  }
}

MT ConnectRibs {
  descriptor { version "0.9"; usage Template; }
  naturalLanguage { summary "Connect corresponding corners of two neighboring ribs; no positional matching or repeat-last behavior."; }
  methodSignature {
    value Point firstBaseLeft source configuration.firstBaseLeft;
    value Point firstBaseRight source configuration.firstBaseRight;
    value Point firstTopRight source configuration.firstTopRight;
    value Point firstTopLeft source configuration.firstTopLeft;
    value Point nextBaseLeft source configuration.nextBaseLeft;
    value Point nextBaseRight source configuration.nextBaseRight;
    value Point nextTopRight source configuration.nextTopRight;
    value Point nextTopLeft source configuration.nextTopLeft;
    output List<Line> rails source geometry.rails;
  }
  configuration {
    parameter Point firstBaseLeft required;
    parameter Point firstBaseRight required;
    parameter Point firstTopRight required;
    parameter Point firstTopLeft required;
    parameter Point nextBaseLeft required;
    parameter Point nextBaseRight required;
    parameter Point nextTopRight required;
    parameter Point nextTopLeft required;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m,0 m,0 m]; rotation [0,0,0,1]; scale [1,1,1]; }
    module Geometry.Curves.TwoPointLine baseLeft { startPoint = inputs.firstBaseLeft; endPoint = inputs.nextBaseLeft; };
    module Geometry.Curves.TwoPointLine baseRight { startPoint = inputs.firstBaseRight; endPoint = inputs.nextBaseRight; };
    module Geometry.Curves.TwoPointLine topRight { startPoint = inputs.firstTopRight; endPoint = inputs.nextTopRight; };
    module Geometry.Curves.TwoPointLine topLeft { startPoint = inputs.firstTopLeft; endPoint = inputs.nextTopLeft; };
    let List<Line> rails = [geometry.baseLeft.line, geometry.baseRight.line, geometry.topRight.line, geometry.topLeft.line];
  }
}

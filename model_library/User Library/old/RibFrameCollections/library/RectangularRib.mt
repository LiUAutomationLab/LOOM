MT RectangularRib {
  descriptor { version "0.9"; usage Template; }
  naturalLanguage { summary "A rectangular rib in a YZ plane, with named corners and four actual straight edges."; }
  methodSignature {
    value Length position source configuration.position;
    value Length width source configuration.width;
    value Length height source configuration.height;
    value Ratio centreY source configuration.centreY;
    value Ratio centreZ source configuration.centreZ;
    output Point baseLeft source geometry.baseLeft.point;
    output Point baseRight source geometry.baseRight.point;
    output Point topRight source geometry.topRight.point;
    output Point topLeft source geometry.topLeft.point;
    output List<Line> edges source geometry.edges;
  }
  configuration {
    parameter Length position required;
    parameter Length width required;
    parameter Length height required;
    parameter Ratio centreY default 0.5;
    parameter Ratio centreZ default 0.5;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m,0 m,0 m]; rotation [0,0,0,1]; scale [1,1,1]; }
    let Length centreU = inputs.width * inputs.centreY;
    let Length centreV = inputs.height * inputs.centreZ;
    let Length left = centreU - inputs.width / 2;
    let Length right = centreU + inputs.width / 2;
    let Length bottom = centreV - inputs.height / 2;
    let Length top = centreV + inputs.height / 2;
    module Geometry.Points.PointXYZ baseLeft { x = inputs.position; y = left; z = bottom; };
    module Geometry.Points.PointXYZ baseRight { x = inputs.position; y = right; z = bottom; };
    module Geometry.Points.PointXYZ topRight { x = inputs.position; y = right; z = top; };
    module Geometry.Points.PointXYZ topLeft { x = inputs.position; y = left; z = top; };
    module Geometry.Curves.TwoPointLine bottomEdge { startPoint = geometry.baseLeft.point; endPoint = geometry.baseRight.point; };
    module Geometry.Curves.TwoPointLine rightEdge { startPoint = geometry.baseRight.point; endPoint = geometry.topRight.point; };
    module Geometry.Curves.TwoPointLine topEdge { startPoint = geometry.topRight.point; endPoint = geometry.topLeft.point; };
    module Geometry.Curves.TwoPointLine leftEdge { startPoint = geometry.topLeft.point; endPoint = geometry.baseLeft.point; };
    let List<Line> edges = [geometry.bottomEdge.line, geometry.rightEdge.line, geometry.topEdge.line, geometry.leftEdge.line];
  }
}

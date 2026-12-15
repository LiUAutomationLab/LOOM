MT RectangleProfile2 {
  descriptor {
    version "0.4"; usage Template;
  }
  about { summary "A reusable four-point, four-line rectangle on a local input plane."; useWhen "Use it to create a rectangle defined by length, width, and height dimensions on a specific plane."; concepts { Geometry.ClosedProfile; } }
  outputs {
    output Profile profile source declarations.profile;
    output Point baseLeft source steps.baseLeft.point;
    output Point baseRight source steps.baseRight.point;
    output Point topLeft source steps.topLeft.point;
    output Point topRight source steps.topRight.point;
    output Line bottomEdge source steps.bottomEdge.line;
    output Line topEdge source steps.topEdge.line;
    output Line leftEdge source steps.leftEdge.line;
    output Line rightEdge source steps.rightEdge.line;
  }
  parameters {
    parameter PlaneSelection plane default "XY";
    parameter Length lx domain [0 mm, 1000000 mm] default 1000 mm;
    parameter Length ly domain [0 mm, 1000000 mm] default 1000 mm;
    parameter Length lz domain [0 mm, 1000000 mm] default 0 mm;
    parameter Length ox domain [-1000000 mm, 1000000 mm] default 0 mm;
    parameter Length oy domain [-1000000 mm, 1000000 mm] default 0 mm;
    parameter Length oz domain [-1000000 mm, 1000000 mm] default 0 mm;
    parameter Ratio cx domain [0, 1] default 0.5;
    parameter Ratio cy domain [0, 1] default 0.5;
    parameter Ratio cz domain [0, 1] default 0.5;
  }
  declarations {
    object Profile profile {
      origin Derived; state Resolved;
      members [bottomEdge, rightEdge, topEdge, leftEdge];
    }
  }

  steps {
    module Geometry.Points.PointXYZ baseLeft;
    module Geometry.Points.PointXYZ baseRight;
    module Geometry.Points.PointXYZ topRight;
    module Geometry.Points.PointXYZ topLeft;
    module Geometry.Curves.TwoPointLine bottomEdge;
    module Geometry.Curves.TwoPointLine rightEdge;
    module Geometry.Curves.TwoPointLine topEdge;
    module Geometry.Curves.TwoPointLine leftEdge;

    declarations.profile.representation = "Rectangle";
    declarations.profile.plane = parameters.plane;
    declarations.profile.closure = "Closed";
    declarations.profile.xSize = planeComponents(parameters.plane, [parameters.lx, parameters.ly, parameters.lz])[0];
    declarations.profile.ySize = planeComponents(parameters.plane, [parameters.lx, parameters.ly, parameters.lz])[1];
    declarations.profile.centreU = planeComponents(parameters.plane, [parameters.cx, parameters.cy, parameters.cz])[0] * declarations.profile.xSize;
    declarations.profile.centreV = planeComponents(parameters.plane, [parameters.cx, parameters.cy, parameters.cz])[1] * declarations.profile.ySize;
    baseLeft.x = parameters.ox + planeCoordinates(parameters.plane, declarations.profile.centreU - declarations.profile.xSize / 2, declarations.profile.centreV - declarations.profile.ySize / 2)[0];
    baseLeft.y = parameters.oy + planeCoordinates(parameters.plane, declarations.profile.centreU - declarations.profile.xSize / 2, declarations.profile.centreV - declarations.profile.ySize / 2)[1];
    baseLeft.z = parameters.oz + planeCoordinates(parameters.plane, declarations.profile.centreU - declarations.profile.xSize / 2, declarations.profile.centreV - declarations.profile.ySize / 2)[2];
    baseRight.x = parameters.ox + planeCoordinates(parameters.plane, declarations.profile.centreU + declarations.profile.xSize / 2, declarations.profile.centreV - declarations.profile.ySize / 2)[0];
    baseRight.y = parameters.oy + planeCoordinates(parameters.plane, declarations.profile.centreU + declarations.profile.xSize / 2, declarations.profile.centreV - declarations.profile.ySize / 2)[1];
    baseRight.z = parameters.oz + planeCoordinates(parameters.plane, declarations.profile.centreU + declarations.profile.xSize / 2, declarations.profile.centreV - declarations.profile.ySize / 2)[2];
    topRight.x = parameters.ox + planeCoordinates(parameters.plane, declarations.profile.centreU + declarations.profile.xSize / 2, declarations.profile.centreV + declarations.profile.ySize / 2)[0];
    topRight.y = parameters.oy + planeCoordinates(parameters.plane, declarations.profile.centreU + declarations.profile.xSize / 2, declarations.profile.centreV + declarations.profile.ySize / 2)[1];
    topRight.z = parameters.oz + planeCoordinates(parameters.plane, declarations.profile.centreU + declarations.profile.xSize / 2, declarations.profile.centreV + declarations.profile.ySize / 2)[2];
    topLeft.x = parameters.ox + planeCoordinates(parameters.plane, declarations.profile.centreU - declarations.profile.xSize / 2, declarations.profile.centreV + declarations.profile.ySize / 2)[0];
    topLeft.y = parameters.oy + planeCoordinates(parameters.plane, declarations.profile.centreU - declarations.profile.xSize / 2, declarations.profile.centreV + declarations.profile.ySize / 2)[1];
    topLeft.z = parameters.oz + planeCoordinates(parameters.plane, declarations.profile.centreU - declarations.profile.xSize / 2, declarations.profile.centreV + declarations.profile.ySize / 2)[2];
    bottomEdge.startPoint = steps.baseLeft.point;
    bottomEdge.endPoint = steps.baseRight.point;
    rightEdge.startPoint = steps.baseRight.point;
    rightEdge.endPoint = steps.topRight.point;
    topEdge.startPoint = steps.topRight.point;
    topEdge.endPoint = steps.topLeft.point;
    leftEdge.startPoint = steps.topLeft.point;
    leftEdge.endPoint = steps.baseLeft.point;
  }

  constraints {
    positive declarations.profile.xSize;
    positive declarations.profile.ySize;
    zero planeComponents(parameters.plane, [parameters.lx, parameters.ly, parameters.lz])[2];
  }

}


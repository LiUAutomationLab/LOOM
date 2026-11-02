MT RectangleProfile2 {
  descriptor {
    version "0.4"; usage Template;
  }
  naturalLanguage { summary "A reusable four-point, four-line rectangle on a local input plane."; concepts { Geometry.ClosedProfile; } }
  methodSignature {
    value PlaneSelection plane source configuration.plane;
    value Length lx source configuration.lx;
    value Length ly source configuration.ly;
    value Length lz source configuration.lz;
    value Length ox source configuration.ox;
    value Length oy source configuration.oy;
    value Length oz source configuration.oz;
    value Ratio cx source configuration.cx;
    value Ratio cy source configuration.cy;
    value Ratio cz source configuration.cz;
    output Profile profile source declarations.profile;
    output Point baseLeft source algorithm.baseLeft.point;
    output Point baseRight source algorithm.baseRight.point;
    output Point topLeft source algorithm.topLeft.point;
    output Point topRight source algorithm.topRight.point;
    output Line bottomEdge source algorithm.bottomEdge.line;
    output Line topEdge source algorithm.topEdge.line;
    output Line leftEdge source algorithm.leftEdge.line;
    output Line rightEdge source algorithm.rightEdge.line;
  }
  configuration {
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

  algorithm {
    module Geometry.Points.PointXYZ baseLeft;
    module Geometry.Points.PointXYZ baseRight;
    module Geometry.Points.PointXYZ topRight;
    module Geometry.Points.PointXYZ topLeft;
    module Geometry.Curves.TwoPointLine bottomEdge;
    module Geometry.Curves.TwoPointLine rightEdge;
    module Geometry.Curves.TwoPointLine topEdge;
    module Geometry.Curves.TwoPointLine leftEdge;

    declarations.profile.representation = "Rectangle";
    declarations.profile.plane = configuration.plane;
    declarations.profile.closure = "Closed";
    declarations.profile.xSize = planeComponents(configuration.plane, [configuration.lx, configuration.ly, configuration.lz])[0];
    declarations.profile.ySize = planeComponents(configuration.plane, [configuration.lx, configuration.ly, configuration.lz])[1];
    declarations.profile.centreU = planeComponents(configuration.plane, [configuration.cx, configuration.cy, configuration.cz])[0] * declarations.profile.xSize;
    declarations.profile.centreV = planeComponents(configuration.plane, [configuration.cx, configuration.cy, configuration.cz])[1] * declarations.profile.ySize;
    baseLeft.x = configuration.ox + planeCoordinates(configuration.plane, declarations.profile.centreU - declarations.profile.xSize / 2, declarations.profile.centreV - declarations.profile.ySize / 2)[0];
    baseLeft.y = configuration.oy + planeCoordinates(configuration.plane, declarations.profile.centreU - declarations.profile.xSize / 2, declarations.profile.centreV - declarations.profile.ySize / 2)[1];
    baseLeft.z = configuration.oz + planeCoordinates(configuration.plane, declarations.profile.centreU - declarations.profile.xSize / 2, declarations.profile.centreV - declarations.profile.ySize / 2)[2];
    baseRight.x = configuration.ox + planeCoordinates(configuration.plane, declarations.profile.centreU + declarations.profile.xSize / 2, declarations.profile.centreV - declarations.profile.ySize / 2)[0];
    baseRight.y = configuration.oy + planeCoordinates(configuration.plane, declarations.profile.centreU + declarations.profile.xSize / 2, declarations.profile.centreV - declarations.profile.ySize / 2)[1];
    baseRight.z = configuration.oz + planeCoordinates(configuration.plane, declarations.profile.centreU + declarations.profile.xSize / 2, declarations.profile.centreV - declarations.profile.ySize / 2)[2];
    topRight.x = configuration.ox + planeCoordinates(configuration.plane, declarations.profile.centreU + declarations.profile.xSize / 2, declarations.profile.centreV + declarations.profile.ySize / 2)[0];
    topRight.y = configuration.oy + planeCoordinates(configuration.plane, declarations.profile.centreU + declarations.profile.xSize / 2, declarations.profile.centreV + declarations.profile.ySize / 2)[1];
    topRight.z = configuration.oz + planeCoordinates(configuration.plane, declarations.profile.centreU + declarations.profile.xSize / 2, declarations.profile.centreV + declarations.profile.ySize / 2)[2];
    topLeft.x = configuration.ox + planeCoordinates(configuration.plane, declarations.profile.centreU - declarations.profile.xSize / 2, declarations.profile.centreV + declarations.profile.ySize / 2)[0];
    topLeft.y = configuration.oy + planeCoordinates(configuration.plane, declarations.profile.centreU - declarations.profile.xSize / 2, declarations.profile.centreV + declarations.profile.ySize / 2)[1];
    topLeft.z = configuration.oz + planeCoordinates(configuration.plane, declarations.profile.centreU - declarations.profile.xSize / 2, declarations.profile.centreV + declarations.profile.ySize / 2)[2];
    bottomEdge.startPoint = algorithm.baseLeft.point;
    bottomEdge.endPoint = algorithm.baseRight.point;
    rightEdge.startPoint = algorithm.baseRight.point;
    rightEdge.endPoint = algorithm.topRight.point;
    topEdge.startPoint = algorithm.topRight.point;
    topEdge.endPoint = algorithm.topLeft.point;
    leftEdge.startPoint = algorithm.topLeft.point;
    leftEdge.endPoint = algorithm.baseLeft.point;
  }

  constraints {
    positive declarations.profile.xSize;
    positive declarations.profile.ySize;
    zero planeComponents(configuration.plane, [configuration.lx, configuration.ly, configuration.lz])[2];
  }

}


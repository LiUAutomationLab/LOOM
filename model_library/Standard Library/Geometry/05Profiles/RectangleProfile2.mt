MT RectangleProfile2 {
  descriptor { version "0.4"; usage Template; }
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
    output Profile profile;
    expose Point baseLeft source geometry.baseLeft;
    expose Point baseRight source geometry.baseRight;
    expose Point topLeft source geometry.topLeft;
    expose Point topRight source geometry.topRight;
    expose Line bottomEdge source geometry.bottomEdge;
    expose Line topEdge source geometry.topEdge;
    expose Line leftEdge source geometry.leftEdge;
    expose Line rightEdge source geometry.rightEdge;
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
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    object Profile profile {
      origin Derived; state Resolved;
      members [bottomEdge, rightEdge, topEdge, leftEdge];
    }
    object Point baseLeft { origin Derived; state Resolved; }
    object Point baseRight { origin Derived; state Resolved; }
    object Point topRight { origin Derived; state Resolved; }
    object Point topLeft { origin Derived; state Resolved; }
    object Line bottomEdge { origin Derived; state Resolved; }
    object Line rightEdge { origin Derived; state Resolved; }
    object Line topEdge { origin Derived; state Resolved; }
    object Line leftEdge { origin Derived; state Resolved; }

    output ClosedProfile profile { realization auto; }


    geometry.profile.representation = "Rectangle";
    geometry.profile.plane = configuration.plane;
    geometry.profile.closure = "Closed";
    geometry.profile.xSize = planeComponents(configuration.plane, [configuration.lx, configuration.ly, configuration.lz])[0];
    geometry.profile.ySize = planeComponents(configuration.plane, [configuration.lx, configuration.ly, configuration.lz])[1];
    geometry.profile.centreU = planeComponents(configuration.plane, [configuration.cx, configuration.cy, configuration.cz])[0] * geometry.profile.xSize;
    geometry.profile.centreV = planeComponents(configuration.plane, [configuration.cx, configuration.cy, configuration.cz])[1] * geometry.profile.ySize;
    geometry.baseLeft = module Geometry.Points.PointXYZ {
      x = configuration.ox + planeCoordinates(configuration.plane, geometry.profile.centreU - geometry.profile.xSize / 2, geometry.profile.centreV - geometry.profile.ySize / 2)[0];
      y = configuration.oy + planeCoordinates(configuration.plane, geometry.profile.centreU - geometry.profile.xSize / 2, geometry.profile.centreV - geometry.profile.ySize / 2)[1];
      z = configuration.oz + planeCoordinates(configuration.plane, geometry.profile.centreU - geometry.profile.xSize / 2, geometry.profile.centreV - geometry.profile.ySize / 2)[2];
    };
    geometry.baseRight = module Geometry.Points.PointXYZ {
      x = configuration.ox + planeCoordinates(configuration.plane, geometry.profile.centreU + geometry.profile.xSize / 2, geometry.profile.centreV - geometry.profile.ySize / 2)[0];
      y = configuration.oy + planeCoordinates(configuration.plane, geometry.profile.centreU + geometry.profile.xSize / 2, geometry.profile.centreV - geometry.profile.ySize / 2)[1];
      z = configuration.oz + planeCoordinates(configuration.plane, geometry.profile.centreU + geometry.profile.xSize / 2, geometry.profile.centreV - geometry.profile.ySize / 2)[2];
    };
    geometry.topRight = module Geometry.Points.PointXYZ {
      x = configuration.ox + planeCoordinates(configuration.plane, geometry.profile.centreU + geometry.profile.xSize / 2, geometry.profile.centreV + geometry.profile.ySize / 2)[0];
      y = configuration.oy + planeCoordinates(configuration.plane, geometry.profile.centreU + geometry.profile.xSize / 2, geometry.profile.centreV + geometry.profile.ySize / 2)[1];
      z = configuration.oz + planeCoordinates(configuration.plane, geometry.profile.centreU + geometry.profile.xSize / 2, geometry.profile.centreV + geometry.profile.ySize / 2)[2];
    };
    geometry.topLeft = module Geometry.Points.PointXYZ {
      x = configuration.ox + planeCoordinates(configuration.plane, geometry.profile.centreU - geometry.profile.xSize / 2, geometry.profile.centreV + geometry.profile.ySize / 2)[0];
      y = configuration.oy + planeCoordinates(configuration.plane, geometry.profile.centreU - geometry.profile.xSize / 2, geometry.profile.centreV + geometry.profile.ySize / 2)[1];
      z = configuration.oz + planeCoordinates(configuration.plane, geometry.profile.centreU - geometry.profile.xSize / 2, geometry.profile.centreV + geometry.profile.ySize / 2)[2];
    };
    geometry.bottomEdge = module Geometry.Curves.TwoPointLine {
      startPoint = geometry.baseLeft;
      endPoint = geometry.baseRight;
    };
    geometry.rightEdge = module Geometry.Curves.TwoPointLine {
      startPoint = geometry.baseRight;
      endPoint = geometry.topRight;
    };
    geometry.topEdge = module Geometry.Curves.TwoPointLine {
      startPoint = geometry.topRight;
      endPoint = geometry.topLeft;
    };
    geometry.leftEdge = module Geometry.Curves.TwoPointLine {
      startPoint = geometry.topLeft;
      endPoint = geometry.baseLeft;
    };

    operation compositePointLine;

  }

  constraints {
    positive geometry.profile.xSize;
    positive geometry.profile.ySize;
    zero planeComponents(configuration.plane, [configuration.lx, configuration.ly, configuration.lz])[2];
  }

}


MT RectangleProfile2 {
  descriptor { version "0.4"; usage Template; }
  naturalLanguage { summary "A reusable four-point, four-line rectangle on a local input plane."; concepts { Geometry.ClosedProfile; } }
  methodSignature {
    value PlaneSelection plane source configuration.plane;
    value Length lx source configuration.lx;
    value Length ly source configuration.ly;
    value Length lz source configuration.lz;
    value Ratio cx source configuration.cx;
    value Ratio cy source configuration.cy;
    value Ratio cz source configuration.cz;
    output Profile profile;
  }
  configuration {
    parameter PlaneSelection plane default "XY";
    parameter Length lx domain [0 mm, 1000000 mm] default 1000 mm;
    parameter Length ly domain [0 mm, 1000000 mm] default 1000 mm;
    parameter Length lz domain [0 mm, 1000000 mm] default 0 mm;
    parameter Ratio cx domain [0, 1] default 0.5;
    parameter Ratio cy domain [0, 1] default 0.5;
    parameter Ratio cz domain [0, 1] default 0.5;
  }
  geometryObjects {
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
  }
  geometryMethods {
    geometryObjects.profile.representation = "Rectangle";
    geometryObjects.profile.plane = configuration.plane;
    geometryObjects.profile.closure = "Closed";
    geometryObjects.profile.xSize = planeComponents(configuration.plane, [configuration.lx, configuration.ly, configuration.lz])[0];
    geometryObjects.profile.ySize = planeComponents(configuration.plane, [configuration.lx, configuration.ly, configuration.lz])[1];
    geometryObjects.profile.centreU = planeComponents(configuration.plane, [configuration.cx, configuration.cy, configuration.cz])[0] * geometryObjects.profile.xSize;
    geometryObjects.profile.centreV = planeComponents(configuration.plane, [configuration.cx, configuration.cy, configuration.cz])[1] * geometryObjects.profile.ySize;
    geometryObjects.baseLeft = module Geometry.Points.PointXYZ {
      x = planeCoordinates(configuration.plane, geometryObjects.profile.centreU - geometryObjects.profile.xSize / 2, geometryObjects.profile.centreV - geometryObjects.profile.ySize / 2)[0];
      y = planeCoordinates(configuration.plane, geometryObjects.profile.centreU - geometryObjects.profile.xSize / 2, geometryObjects.profile.centreV - geometryObjects.profile.ySize / 2)[1];
      z = planeCoordinates(configuration.plane, geometryObjects.profile.centreU - geometryObjects.profile.xSize / 2, geometryObjects.profile.centreV - geometryObjects.profile.ySize / 2)[2];
    };
    geometryObjects.baseRight = module Geometry.Points.PointXYZ {
      x = planeCoordinates(configuration.plane, geometryObjects.profile.centreU + geometryObjects.profile.xSize / 2, geometryObjects.profile.centreV - geometryObjects.profile.ySize / 2)[0];
      y = planeCoordinates(configuration.plane, geometryObjects.profile.centreU + geometryObjects.profile.xSize / 2, geometryObjects.profile.centreV - geometryObjects.profile.ySize / 2)[1];
      z = planeCoordinates(configuration.plane, geometryObjects.profile.centreU + geometryObjects.profile.xSize / 2, geometryObjects.profile.centreV - geometryObjects.profile.ySize / 2)[2];
    };
    geometryObjects.topRight = module Geometry.Points.PointXYZ {
      x = planeCoordinates(configuration.plane, geometryObjects.profile.centreU + geometryObjects.profile.xSize / 2, geometryObjects.profile.centreV + geometryObjects.profile.ySize / 2)[0];
      y = planeCoordinates(configuration.plane, geometryObjects.profile.centreU + geometryObjects.profile.xSize / 2, geometryObjects.profile.centreV + geometryObjects.profile.ySize / 2)[1];
      z = planeCoordinates(configuration.plane, geometryObjects.profile.centreU + geometryObjects.profile.xSize / 2, geometryObjects.profile.centreV + geometryObjects.profile.ySize / 2)[2];
    };
    geometryObjects.topLeft = module Geometry.Points.PointXYZ {
      x = planeCoordinates(configuration.plane, geometryObjects.profile.centreU - geometryObjects.profile.xSize / 2, geometryObjects.profile.centreV + geometryObjects.profile.ySize / 2)[0];
      y = planeCoordinates(configuration.plane, geometryObjects.profile.centreU - geometryObjects.profile.xSize / 2, geometryObjects.profile.centreV + geometryObjects.profile.ySize / 2)[1];
      z = planeCoordinates(configuration.plane, geometryObjects.profile.centreU - geometryObjects.profile.xSize / 2, geometryObjects.profile.centreV + geometryObjects.profile.ySize / 2)[2];
    };
    geometryObjects.bottomEdge = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.baseLeft;
      endPoint = geometryObjects.baseRight;
    };
    geometryObjects.rightEdge = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.baseRight;
      endPoint = geometryObjects.topRight;
    };
    geometryObjects.topEdge = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.topRight;
      endPoint = geometryObjects.topLeft;
    };
    geometryObjects.leftEdge = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.topLeft;
      endPoint = geometryObjects.baseLeft;
    };
  
    operation compositePointLine;
  }
  constraints {
    positive geometryObjects.profile.xSize;
    positive geometryObjects.profile.ySize;
    zero planeComponents(configuration.plane, [configuration.lx, configuration.ly, configuration.lz])[2];
  }
  
}


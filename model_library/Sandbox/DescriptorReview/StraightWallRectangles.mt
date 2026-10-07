MT StraightWallRectangles {
  descriptor { version "0.4"; usage Instance; source "IFC"; sourceFile "wall-extruded-solid.ifc"; }
  naturalLanguage { summary "Two reusable rectangular profiles joined by four corner lines form a parametric wall skeleton."; concepts { Geometry.Profile; Geometry.GeometricRegion; } }
  configuration {
    parameter Length length domain [1 mm, 1000000 mm] default 5000 mm;
    parameter Length thickness domain [1 mm, 1000000 mm] default 270 mm;
    parameter Length height domain [1 mm, 1000000 mm] default 2000 mm;
    parameter Ratio centreX domain [0, 1] default 0.5;
    parameter Ratio centreY domain [0, 1] default 0.5;
  }
  engineering {
    product building { label "Building"; }
    component wall { parent building; quantity 1; label "Wall"; geometry wallAssembly; }
  }
  geometryObjects {
    frame CoordinateFrame wallFrame { translation [0 mm, 0 mm, 0 mm]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    frame CoordinateFrame topFrame { parent wallFrame; translation [0 mm, 0 mm, configuration.height]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    object Profile footprint { owner wall; frame wallFrame; origin Derived; state Resolved; }
    object Profile top { owner wall; label "Top rectangle"; frame topFrame; origin Derived; state Resolved; }
    object GeometricRegion body { owner wall; frame wallFrame; origin Provided; state Resolved; }
    object Point axisStart { owner wall; frame wallFrame; origin Provided; state Resolved; }
    object Point axisEnd { owner wall; frame wallFrame; origin Provided; state Resolved; }
    object Line referenceLine { owner wall; origin Provided; state Resolved; }
    object Line vertical0 { owner wall; origin Derived; state Resolved; }
    object Line vertical1 { owner wall; origin Derived; state Resolved; }
    object Line vertical2 { owner wall; origin Derived; state Resolved; }
    object Line vertical3 { owner wall; origin Derived; state Resolved; }
    object GeometricAssembly wallSkeleton { owner wall; frame wallFrame; origin Derived; state Resolved; members [footprint, top, vertical0, vertical1, vertical2, vertical3]; }
    object GeometricAssembly wallAssembly { owner wall; frame wallFrame; origin Derived; state Resolved; members [body, referenceLine, wallSkeleton]; }
    relationships {
      relation BoundaryOf envelope { boundary wallSkeleton; region body; }
      relation ReferenceFor axis { reference referenceLine; target body; }
    }
  }
  geometryMethods {
    geometryObjects.footprint = module Geometry.Profiles.RectangleProfile2 {
      plane = "XY"; lx = configuration.length; ly = configuration.thickness; lz = 0 mm;
      cx = configuration.centreX; cy = configuration.centreY; cz = 0;
    };
    geometryObjects.top = module Geometry.Profiles.RectangleProfile2 {
      plane = "XY"; lx = configuration.length; ly = configuration.thickness; lz = 0 mm;
      cx = configuration.centreX; cy = configuration.centreY; cz = 0;
    };
    geometryObjects.body.representation = "StraightSweep";
    geometryObjects.body.profile = geometryObjects.footprint;
    geometryObjects.body.direction = [0, 0, 1];
    geometryObjects.body.depth = configuration.height;
    geometryObjects.axisStart.coordinates = [0 mm, 0 mm, 0 mm];
    geometryObjects.axisEnd.coordinates = [configuration.length, 0 mm, 0 mm];
    geometryObjects.referenceLine.startPoint = geometryObjects.axisStart;
    geometryObjects.referenceLine.endPoint = geometryObjects.axisEnd;
    geometryObjects.axisStart = module Geometry.Points.PointXYZ {};
    geometryObjects.axisEnd = module Geometry.Points.PointXYZ {};
    geometryObjects.referenceLine = module Geometry.Curves.TwoPointLine {};
    geometryObjects.vertical0 = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.footprint.baseLeft; endPoint = geometryObjects.top.baseLeft;
    };
    geometryObjects.vertical1 = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.footprint.baseRight; endPoint = geometryObjects.top.baseRight;
    };
    geometryObjects.vertical2 = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.footprint.topRight; endPoint = geometryObjects.top.topRight;
    };
    geometryObjects.vertical3 = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.footprint.topLeft; endPoint = geometryObjects.top.topLeft;
    };
  }
}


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
  geometry {
    frame CoordinateFrame wallFrame { translation [0 mm, 0 mm, 0 mm]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    object Profile footprint { owner wall; frame wallFrame; origin Derived; state Resolved; }
    object Profile top { owner wall; label "Top rectangle"; frame wallFrame; origin Derived; state Resolved; }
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


    geometry.footprint = module Geometry.Profiles.RectangleProfile2 {
      plane = "XY"; lx = configuration.length; ly = configuration.thickness; lz = 0 mm;
      cx = configuration.centreX; cy = configuration.centreY; cz = 0;
    };
    geometry.top = module Geometry.Profiles.RectangleProfile2 {
      plane = "XY"; lx = configuration.length; ly = configuration.thickness; lz = 0 mm;
      oz = configuration.height;
      cx = configuration.centreX; cy = configuration.centreY; cz = 0;
    };
    geometry.body.representation = "StraightSweep";
    geometry.body.profile = geometry.footprint;
    geometry.body.direction = [0, 0, 1];
    geometry.body.depth = configuration.height;
    geometry.axisStart.coordinates = [0 mm, 0 mm, 0 mm];
    geometry.axisEnd.coordinates = [configuration.length, 0 mm, 0 mm];
    geometry.referenceLine.startPoint = geometry.axisStart;
    geometry.referenceLine.endPoint = geometry.axisEnd;
    geometry.axisStart = module Geometry.Points.PointXYZ {};
    geometry.axisEnd = module Geometry.Points.PointXYZ {};
    geometry.referenceLine = module Geometry.Curves.TwoPointLine {};
    geometry.vertical0 = module Geometry.Curves.TwoPointLine {
      startPoint = geometry.footprint.baseLeft; endPoint = geometry.top.baseLeft;
    };
    geometry.vertical1 = module Geometry.Curves.TwoPointLine {
      startPoint = geometry.footprint.baseRight; endPoint = geometry.top.baseRight;
    };
    geometry.vertical2 = module Geometry.Curves.TwoPointLine {
      startPoint = geometry.footprint.topRight; endPoint = geometry.top.topRight;
    };
    geometry.vertical3 = module Geometry.Curves.TwoPointLine {
      startPoint = geometry.footprint.topLeft; endPoint = geometry.top.topLeft;
    };

  }

}


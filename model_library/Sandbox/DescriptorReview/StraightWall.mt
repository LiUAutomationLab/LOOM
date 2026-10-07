// Native MT descriptor. Methods generate the point/line preview; other geometry is descriptive.
MT StraightWall {
  descriptor {
    version "0.3";
    kind GeometryDescriptor;
    usage Instance;
    id wallReview;
    source "IFC";
    sourceFile "wall-extruded-solid.ifc";
  }

  naturalLanguage {
    summary "One placed rectangular region, its supplied reference line, and a derived twelve-edge skeleton.";
    concepts { Geometry.Example; Geometry.Profile; Geometry.GeometricRegion; }
  }

  configuration {
    parameter Length length default 5 m;
    parameter Length thickness default 0.27 m;
    parameter Length height default 2 m;
    parameter Length profileCenterX default 2.5 m;
    parameter Length profileCenterY default 0.135 m;
    parameter Length axisLength default 5 m;
  }

  engineering {
    product building {
      label "Building";
      origin Provided;
      geometryState Placeholder;
    }
    component wall {
      sourceId "0DWgwt6o1FOx7466fPk$jl";
      parent building;
      parentRelation ContainedIn;
      quantity 1;
      label "Wall";
      geometry wallAssembly;
      origin Provided;
    }
  }

  geometryObjects {
    conventions {
      dimension 3;
      handedness Right;
      lengthUnit m;
      angleUnit deg;
      vectorConvention Column;
      transformOrder [Translation, Rotation, Scale];
      rotationFormat QuaternionXYZW;
      tolerance 0.0000001 m;
    }

    frame CoordinateFrame world {
      parent none;
      translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1];
    }
    // Containment does not imply that placements inherit from the building.
    frame CoordinateFrame wallFrame {
      parent world;
      translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1];
    }
    frame CoordinateFrame footprintFrame {
      parent wallFrame;
      translation [configuration.profileCenterX, configuration.profileCenterY, 0 m];
      rotation [0, 0, 0, 1]; scale [1, 1, 1];
    }

    object Profile footprint {
      owner wall; frame footprintFrame;
      representation Rectangle; plane XY; closure Closed;
      xSize configuration.length; ySize configuration.thickness;
      origin Provided; state Resolved;
    }
    // A mathematical shape description, not a CAD method invocation.
    object GeometricRegion body {
      owner wall; frame wallFrame;
      representation StraightSweep; profile footprint;
      direction [0, 0, 1]; depth configuration.height;
      origin Provided; state Resolved;
    }

    object Point axisStart {
      frame wallFrame; coordinates [0 m, 0 m, 0 m];
      origin Provided; state Resolved;
    }
    object Point axisEnd {
      frame wallFrame; coordinates [configuration.axisLength, 0 m, 0 m];
      origin Provided; state Resolved;
    }
    object Line referenceLine {
      owner wall; startPoint axisStart; endPoint axisEnd;
      origin Provided; state Resolved;
    }

    object Point b0 { frame footprintFrame; origin Derived; state Resolved; }
    object Point b1 { frame footprintFrame; origin Derived; state Resolved; }
    object Point b2 { frame footprintFrame; origin Derived; state Resolved; }
    object Point b3 { frame footprintFrame; origin Derived; state Resolved; }
    object Point t0 { frame footprintFrame; origin Derived; state Resolved; }
    object Point t1 { frame footprintFrame; origin Derived; state Resolved; }
    object Point t2 { frame footprintFrame; origin Derived; state Resolved; }
    object Point t3 { frame footprintFrame; origin Derived; state Resolved; }

    object Line bottom01 { origin Derived; state Resolved; }
    object Line bottom12 { origin Derived; state Resolved; }
    object Line bottom23 { origin Derived; state Resolved; }
    object Line bottom30 { origin Derived; state Resolved; }
    object Line top01 { origin Derived; state Resolved; }
    object Line top12 { origin Derived; state Resolved; }
    object Line top23 { origin Derived; state Resolved; }
    object Line top30 { origin Derived; state Resolved; }
    object Line vertical0 { origin Derived; state Resolved; }
    object Line vertical1 { origin Derived; state Resolved; }
    object Line vertical2 { origin Derived; state Resolved; }
    object Line vertical3 { origin Derived; state Resolved; }

    object GeometricAssembly wallSkeleton {
      owner wall; frame wallFrame; origin Derived; state Resolved;
      members [bottom01, bottom12, bottom23, bottom30, top01, top12, top23, top30, vertical0, vertical1, vertical2, vertical3];
    }
    object GeometricAssembly wallAssembly {
      owner wall; frame wallFrame; origin Provided; state Resolved;
      members [body, referenceLine, wallSkeleton];
    }


    relationships {
      relation BoundaryOf envelope { boundary wallSkeleton; region body; origin Derived; }
      relation ReferenceFor axis { reference referenceLine; target body; origin Provided; }
    }
  }


  geometryMethods {
    module Geometry.Points.PointXYZ axisStartM = geometryObjects.axisStart;

    module Geometry.Points.PointXYZ axisEndM = geometryObjects.axisEnd;

    module Geometry.Curves.TwoPointLine referenceLineM = geometryObjects.referenceLine;

    module Geometry.Points.PointXYZ b0M = geometryObjects.b0;
    b0M.x = -geometryObjects.footprint.xSize / 2;
    b0M.y = -geometryObjects.footprint.ySize / 2;
    b0M.z = 0 m;

    module Geometry.Points.PointXYZ b1M = geometryObjects.b1;
    b1M.x = geometryObjects.footprint.xSize / 2;
    b1M.y = -geometryObjects.footprint.ySize / 2;
    b1M.z = 0 m;

    module Geometry.Points.PointXYZ b2M = geometryObjects.b2;
    b2M.x = geometryObjects.footprint.xSize / 2;
    b2M.y = geometryObjects.footprint.ySize / 2;
    b2M.z = 0 m;

    module Geometry.Points.PointXYZ b3M = geometryObjects.b3;
    b3M.x = -geometryObjects.footprint.xSize / 2;
    b3M.y = geometryObjects.footprint.ySize / 2;
    b3M.z = 0 m;

    module Geometry.Points.PointOffset t0M = geometryObjects.t0;
    t0M.referencePoint = geometryObjects.b0;
    t0M.dx = geometryObjects.body.direction[0] * geometryObjects.body.depth;
    t0M.dy = geometryObjects.body.direction[1] * geometryObjects.body.depth;
    t0M.dz = geometryObjects.body.direction[2] * geometryObjects.body.depth;

    module Geometry.Points.PointOffset t1M = geometryObjects.t1;
    t1M.referencePoint = geometryObjects.b1;
    t1M.dx = geometryObjects.body.direction[0] * geometryObjects.body.depth;
    t1M.dy = geometryObjects.body.direction[1] * geometryObjects.body.depth;
    t1M.dz = geometryObjects.body.direction[2] * geometryObjects.body.depth;

    module Geometry.Points.PointOffset t2M = geometryObjects.t2;
    t2M.referencePoint = geometryObjects.b2;
    t2M.dx = geometryObjects.body.direction[0] * geometryObjects.body.depth;
    t2M.dy = geometryObjects.body.direction[1] * geometryObjects.body.depth;
    t2M.dz = geometryObjects.body.direction[2] * geometryObjects.body.depth;

    module Geometry.Points.PointOffset t3M = geometryObjects.t3;
    t3M.referencePoint = geometryObjects.b3;
    t3M.dx = geometryObjects.body.direction[0] * geometryObjects.body.depth;
    t3M.dy = geometryObjects.body.direction[1] * geometryObjects.body.depth;
    t3M.dz = geometryObjects.body.direction[2] * geometryObjects.body.depth;

    module Geometry.Curves.TwoPointLine bottom01M = geometryObjects.bottom01;
    bottom01M.startPoint = geometryObjects.b0;
    bottom01M.endPoint = geometryObjects.b1;

    module Geometry.Curves.TwoPointLine bottom12M = geometryObjects.bottom12;
    bottom12M.startPoint = geometryObjects.b1;
    bottom12M.endPoint = geometryObjects.b2;

    module Geometry.Curves.TwoPointLine bottom23M = geometryObjects.bottom23;
    bottom23M.startPoint = geometryObjects.b2;
    bottom23M.endPoint = geometryObjects.b3;

    module Geometry.Curves.TwoPointLine bottom30M = geometryObjects.bottom30;
    bottom30M.startPoint = geometryObjects.b3;
    bottom30M.endPoint = geometryObjects.b0;

    module Geometry.Curves.TwoPointLine top01M = geometryObjects.top01;
    top01M.startPoint = geometryObjects.t0;
    top01M.endPoint = geometryObjects.t1;

    module Geometry.Curves.TwoPointLine top12M = geometryObjects.top12;
    top12M.startPoint = geometryObjects.t1;
    top12M.endPoint = geometryObjects.t2;

    module Geometry.Curves.TwoPointLine top23M = geometryObjects.top23;
    top23M.startPoint = geometryObjects.t2;
    top23M.endPoint = geometryObjects.t3;

    module Geometry.Curves.TwoPointLine top30M = geometryObjects.top30;
    top30M.startPoint = geometryObjects.t3;
    top30M.endPoint = geometryObjects.t0;

    module Geometry.Curves.TwoPointLine vertical0M = geometryObjects.vertical0;
    vertical0M.startPoint = geometryObjects.b0;
    vertical0M.endPoint = geometryObjects.t0;

    module Geometry.Curves.TwoPointLine vertical1M = geometryObjects.vertical1;
    vertical1M.startPoint = geometryObjects.b1;
    vertical1M.endPoint = geometryObjects.t1;

    module Geometry.Curves.TwoPointLine vertical2M = geometryObjects.vertical2;
    vertical2M.startPoint = geometryObjects.b2;
    vertical2M.endPoint = geometryObjects.t2;

    module Geometry.Curves.TwoPointLine vertical3M = geometryObjects.vertical3;
    vertical3M.startPoint = geometryObjects.b3;
    vertical3M.endPoint = geometryObjects.t3;

  }

  annotation {
    diagram {
      canvas width 1100 height 640;
      place footprint x 100 y 140;
      place referenceLine x 100 y 440;
      place body x 430 y 140;
      place wallSkeleton x 760 y 140;
      place wallAssembly x 760 y 440;
    }
    preferredView diagram;
  }
}

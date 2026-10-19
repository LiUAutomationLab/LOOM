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

  geometry {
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
    object Profile footprint {
      owner wall; frame world;
      representation Rectangle; plane XY; closure Closed;
      xSize configuration.length; ySize configuration.thickness;
      origin Provided; state Resolved;
    }
    // A mathematical shape description, not a CAD method invocation.
    object GeometricRegion body {
      owner wall; frame world;
      representation StraightSweep; profile footprint;
      direction [0, 0, 1]; depth configuration.height;
      origin Provided; state Resolved;
    }

    object Point axisStart {
      frame world; coordinates [0 m, 0 m, 0 m];
      origin Provided; state Resolved;
    }
    object Point axisEnd {
      frame world; coordinates [configuration.axisLength, 0 m, 0 m];
      origin Provided; state Resolved;
    }
    object Line referenceLine {
      owner wall; startPoint axisStart; endPoint axisEnd;
      origin Provided; state Resolved;
    }

    object Point b0 { frame world; origin Derived; state Resolved; }
    object Point b1 { frame world; origin Derived; state Resolved; }
    object Point b2 { frame world; origin Derived; state Resolved; }
    object Point b3 { frame world; origin Derived; state Resolved; }
    object Point t0 { frame world; origin Derived; state Resolved; }
    object Point t1 { frame world; origin Derived; state Resolved; }
    object Point t2 { frame world; origin Derived; state Resolved; }
    object Point t3 { frame world; origin Derived; state Resolved; }
    object Line bottom12 { origin Derived; state Resolved; }
    object Line bottom23 { origin Derived; state Resolved; }
    object Line bottom30 { origin Derived; state Resolved; }
    object Line top12 { origin Derived; state Resolved; }
    object Line top23 { origin Derived; state Resolved; }
    object Line top30 { origin Derived; state Resolved; }
    object Line vertical2 { origin Derived; state Resolved; }
    object Line vertical3 { origin Derived; state Resolved; }

    object GeometricAssembly wallSkeleton {
      owner wall; frame world; origin Derived; state Resolved;
      members [geometry.rectangleProfile_reuse_1.bottomEdge, bottom12, bottom23, bottom30, geometry.rectangleProfile_reuse_1.topEdge, top12, top23, top30, geometry.rectangleProfile_reuse_1.leftEdge, geometry.rectangleProfile_reuse_1.rightEdge, vertical2, vertical3];
    }
    object GeometricAssembly wallAssembly {
      owner wall; frame world; origin Provided; state Resolved;
      members [body, referenceLine, wallSkeleton];
    }


    relationships {
      relation BoundaryOf envelope { boundary wallSkeleton; region body; origin Derived; }
      relation ReferenceFor axis { reference referenceLine; target body; origin Provided; }
    }


    module Geometry.Points.PointXYZ axisStartM = geometry.axisStart;

    module Geometry.Points.PointXYZ axisEndM = geometry.axisEnd;

    module Geometry.Curves.TwoPointLine referenceLineM = geometry.referenceLine;

    module Geometry.Points.PointXYZ b0M = geometry.b0;
    b0M.x = configuration.profileCenterX - geometry.footprint.xSize / 2;
    b0M.y = configuration.profileCenterY - geometry.footprint.ySize / 2;
    b0M.z = 0 m;

    module Geometry.Points.PointXYZ b1M = geometry.b1;
    b1M.x = configuration.profileCenterX + geometry.footprint.xSize / 2;
    b1M.y = configuration.profileCenterY - geometry.footprint.ySize / 2;
    b1M.z = 0 m;

    module Geometry.Points.PointXYZ b2M = geometry.b2;
    b2M.x = configuration.profileCenterX + geometry.footprint.xSize / 2;
    b2M.y = configuration.profileCenterY + geometry.footprint.ySize / 2;
    b2M.z = 0 m;

    module Geometry.Points.PointXYZ b3M = geometry.b3;
    b3M.x = configuration.profileCenterX - geometry.footprint.xSize / 2;
    b3M.y = configuration.profileCenterY + geometry.footprint.ySize / 2;
    b3M.z = 0 m;

    module Geometry.Points.PointOffset t0M = geometry.t0;
    t0M.referencePoint = geometry.b0;
    t0M.dx = geometry.body.direction[0] * geometry.body.depth;
    t0M.dy = geometry.body.direction[1] * geometry.body.depth;
    t0M.dz = geometry.body.direction[2] * geometry.body.depth;

    module Geometry.Points.PointOffset t1M = geometry.t1;
    t1M.referencePoint = geometry.b1;
    t1M.dx = geometry.body.direction[0] * geometry.body.depth;
    t1M.dy = geometry.body.direction[1] * geometry.body.depth;
    t1M.dz = geometry.body.direction[2] * geometry.body.depth;

    module Geometry.Points.PointOffset t2M = geometry.t2;
    t2M.referencePoint = geometry.b2;
    t2M.dx = geometry.body.direction[0] * geometry.body.depth;
    t2M.dy = geometry.body.direction[1] * geometry.body.depth;
    t2M.dz = geometry.body.direction[2] * geometry.body.depth;

    module Geometry.Points.PointOffset t3M = geometry.t3;
    t3M.referencePoint = geometry.b3;
    t3M.dx = geometry.body.direction[0] * geometry.body.depth;
    t3M.dy = geometry.body.direction[1] * geometry.body.depth;
    t3M.dz = geometry.body.direction[2] * geometry.body.depth;

    module Geometry.Curves.TwoPointLine bottom12M = geometry.bottom12;
    bottom12M.startPoint = geometry.b1;
    bottom12M.endPoint = geometry.b2;

    module Geometry.Curves.TwoPointLine bottom23M = geometry.bottom23;
    bottom23M.startPoint = geometry.b2;
    bottom23M.endPoint = geometry.b3;

    module Geometry.Curves.TwoPointLine bottom30M = geometry.bottom30;
    bottom30M.startPoint = geometry.b3;
    bottom30M.endPoint = geometry.b0;

    module Geometry.Curves.TwoPointLine top12M = geometry.top12;
    top12M.startPoint = geometry.t1;
    top12M.endPoint = geometry.t2;

    module Geometry.Curves.TwoPointLine top23M = geometry.top23;
    top23M.startPoint = geometry.t2;
    top23M.endPoint = geometry.t3;

    module Geometry.Curves.TwoPointLine top30M = geometry.top30;
    top30M.startPoint = geometry.t3;
    top30M.endPoint = geometry.t0;

    module Geometry.Curves.TwoPointLine vertical2M = geometry.vertical2;
    vertical2M.startPoint = geometry.b2;
    vertical2M.endPoint = geometry.t2;

    module Geometry.Curves.TwoPointLine vertical3M = geometry.vertical3;
    vertical3M.startPoint = geometry.b3;
    vertical3M.endPoint = geometry.t3;



    module Geometry.Profiles.RectangleProfile2 rectangleProfile_reuse_1 {
      label "rectangleProfile_reuse_1";
      plane = "XZ";
      lx = (configuration.profileCenterX + geometry.footprint.xSize / 2) - (configuration.profileCenterX - geometry.footprint.xSize / 2);
      ly = 0 m;
      lz = ((0 m) + (geometry.body.direction[2] * geometry.body.depth)) - (0 m);
      ox = configuration.profileCenterX - geometry.footprint.xSize / 2;
      oy = configuration.profileCenterY - geometry.footprint.ySize / 2;
      oz = 0 m;
      cx = 0.5;
      cy = 0.5;
      cz = 0.5;
    };
  }




  annotation {

    diagram {
      canvas width 1100 height 640;
      place footprint x 100 y 140;
      place referenceLine x 100 y 440;
      place body x 430 y 140;
      place wallSkeleton x 760 y 140;
      place wallAssembly x 760 y 440;

      place wall_body x 430 y 140;
      place wall_footprint x 100 y 140;
      place wall_reference_line x 100 y 440;
      place wall_wall_assembly x 760 y 440;
      place wall_wall_skeleton x 760 y 140;
    }
    preferredView diagram;
  }
}

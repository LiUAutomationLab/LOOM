MT Wall {
  descriptor { version "0.4"; usage Instance; designId "straightwall"; componentId "wall"; savedRevision 42; }
  naturalLanguage { summary "One placed rectangular region, its supplied reference line, and a derived twelve-edge skeleton."; }
  configuration {
    parameter Length length default 5.0 m;
    parameter Length thickness default 0.27 m;
    parameter Length height default 2.0 m;
    parameter Ratio profile_center_x domain [0 , 1 ] default 0.5 ;
    parameter Ratio profile_center_y domain [0 , 1 ] default 0.5 ;
    parameter Length axis_length default 5.0 m;
  }
  engineering {
    product product { label "Building"; }
    function describe_wall { label "Unspecified function of Wall."; }
    component wall { label "Wall"; parent product; quantity 1; role "Source-described component."; functions [describe_wall]; sourceId "0DWgwt6o1FOx7466fPk$jl"; geometry geometryObjects; }
  }
  geometryObjects {
    conventions { lengthUnit m; angleUnit rad; handedness Right; }
    frame CoordinateFrame world {
      translation [0.0, 0.0, 0.0];
      rotation [0.0, 0.0, 0.0, 1.0];
      scale [1.0, 1.0, 1.0];
    }
    frame CoordinateFrame wall_frame {
      parent world;
      translation [0.0, 0.0, 0.0];
      rotation [0.0, 0.0, 0.0, 1.0];
      scale [1.0, 1.0, 1.0];
    }
    frame CoordinateFrame top_frame {
      parent wall_frame;
      translation [0.0, 0.0, configuration.height];
      rotation [0.0, 0.0, 0.0, 1.0];
      scale [1.0, 1.0, 1.0];
    }
    object Profile footprint {
      owner wall; label "Footprint"; origin Derived; state Resolved; frame wall_frame;
    }
    object Profile top {
      owner wall; label "Top rectangle"; origin Derived; state Resolved; frame top_frame;
    }
    object GeometricRegion body {
      owner wall; label "Body"; origin Provided; state Resolved; frame wall_frame;
    }
    object Point axisStart {
      owner wall; label "Axis Start"; origin Provided; state Resolved; frame world;
    }
    object Point axisEnd {
      owner wall; label "Axis End"; origin Provided; state Resolved; frame world;
    }
    object Line referenceLine {
      owner wall; label "Reference Line"; origin Provided; state Resolved; frame world;
    }
    object Line vertical0 {
      owner wall; label "Vertical0"; origin Derived; state Resolved; frame world;
    }
    object Line vertical1 {
      owner wall; label "Vertical1"; origin Derived; state Resolved; frame world;
    }
    object Line vertical2 {
      owner wall; label "Vertical2"; origin Derived; state Resolved; frame world;
    }
    object Line vertical3 {
      owner wall; label "Vertical3"; origin Derived; state Resolved; frame world;
    }
    object GeometricAssembly wallSkeleton {
      owner wall; label "Wall Skeleton"; origin Derived; state Resolved; frame wall_frame;
      members [footprint, top, vertical0, vertical1, vertical2, vertical3];
    }
    object GeometricAssembly wallAssembly {
      owner wall; label "Wall Assembly"; origin Derived; state Resolved; frame wall_frame;
      members [body, referenceLine, wallSkeleton];
    }
    relationships {
      relation BoundaryOf relation20 { region body; boundary wallSkeleton; }
      relation ReferenceFor relation21 { reference referenceLine; target body; }
    }
  }
  geometryMethods {
    geometryObjects.body.depth = configuration.height;
    geometryObjects.body.direction = [0.0, 0.0, 1.0];
    geometryObjects.body.representation = "StraightSweep";
    geometryObjects.body.profile = geometryObjects.footprint;
    geometryObjects.axisStart.coordinates = [0.0, 0.0, 0.0];
    geometryObjects.axisEnd.coordinates = [configuration.axis_length, 0.0, 0.0];
    geometryObjects.referenceLine.startPoint = geometryObjects.axisStart;
    geometryObjects.referenceLine.endPoint = geometryObjects.axisEnd;
    geometryObjects.footprint = module Geometry.Profiles.RectangleProfile2 {
      plane = "XY";
      lx = configuration.length;
      ly = configuration.thickness;
      lz = 0.0;
      cx = configuration.profile_center_x;
      cy = configuration.profile_center_y;
      cz = 0.0;
    };
    geometryObjects.top = module Geometry.Profiles.RectangleProfile2 {
      plane = "XY";
      lx = configuration.length;
      ly = configuration.thickness;
      lz = 0.0;
      cx = configuration.profile_center_x;
      cy = configuration.profile_center_y;
      cz = 0.0;
    };
    geometryObjects.axisStart = module Geometry.Points.PointXYZ {
    };
    geometryObjects.axisEnd = module Geometry.Points.PointXYZ {
    };
    geometryObjects.referenceLine = module Geometry.Curves.TwoPointLine {
    };
    geometryObjects.vertical0 = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.footprint.baseLeft;
      endPoint = geometryObjects.top.baseLeft;
    };
    geometryObjects.vertical1 = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.footprint.baseRight;
      endPoint = geometryObjects.top.baseRight;
    };
    geometryObjects.vertical2 = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.footprint.topRight;
      endPoint = geometryObjects.top.topRight;
    };
    geometryObjects.vertical3 = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.footprint.topLeft;
      endPoint = geometryObjects.top.topLeft;
    };
  }
  annotation {
    identities {
      object "footprint" id "wall_footprint";
      object "top" id "wall_top";
      object "body" id "wall_body";
      object "axisStart" id "wall_axis_start";
      object "axisEnd" id "wall_axis_end";
      object "referenceLine" id "wall_reference_line";
      object "vertical0" id "wall_vertical0";
      object "vertical1" id "wall_vertical1";
      object "vertical2" id "wall_vertical2";
      object "vertical3" id "wall_vertical3";
      object "wallSkeleton" id "wall_wall_skeleton";
      object "wallAssembly" id "wall_wall_assembly";
      object "footprint.baseLeft" id "wall_b0";
      object "footprint.baseRight" id "wall_b1";
      object "footprint.topRight" id "wall_b2";
      object "footprint.topLeft" id "wall_b3";
      object "footprint.bottomEdge" id "wall_bottom01";
      object "footprint.rightEdge" id "wall_bottom12";
      object "footprint.topEdge" id "wall_bottom23";
      object "footprint.leftEdge" id "wall_bottom30";
      object "top.baseLeft" id "wall_t0";
      object "top.baseRight" id "wall_t1";
      object "top.topRight" id "wall_t2";
      object "top.topLeft" id "wall_t3";
      object "top.bottomEdge" id "wall_top01";
      object "top.rightEdge" id "wall_top12";
      object "top.topEdge" id "wall_top23";
      object "top.leftEdge" id "wall_top30";
      parameter "length" id "wall_length";
      parameter "thickness" id "wall_thickness";
      parameter "height" id "wall_height";
      parameter "profile_center_x" id "wall_profile_center_x";
      parameter "profile_center_y" id "wall_profile_center_y";
      parameter "axis_length" id "wall_axis_length";
      frame "world" id "wall_world";
      frame "wall_frame" id "wall_wall_frame";
      frame "top_frame" id "wall_top_frame";
      method "footprint" catalog "method_rectangleprofile2_compositepointline" id "realize_footprint";
      method "top" catalog "method_rectangleprofile2_compositepointline" id "realize_top";
      method "axisStart" catalog "method_pointxyz_pointxyz" id "axis_start_method";
      method "axisEnd" catalog "method_pointxyz_pointxyz" id "axis_end_method";
      method "referenceLine" catalog "method_twopointline_linebetweenpoints" id "reference_line_method";
      method "vertical0" catalog "method_twopointline_linebetweenpoints" id "vertical0_method";
      method "vertical1" catalog "method_twopointline_linebetweenpoints" id "vertical1_method";
      method "vertical2" catalog "method_twopointline_linebetweenpoints" id "vertical2_method";
      method "vertical3" catalog "method_twopointline_linebetweenpoints" id "vertical3_method";
      method "footprint.baseLeft" catalog "method_pointxyz_pointxyz" id "b0_method";
      method "footprint.baseRight" catalog "method_pointxyz_pointxyz" id "b1_method";
      method "footprint.topRight" catalog "method_pointxyz_pointxyz" id "b2_method";
      method "footprint.topLeft" catalog "method_pointxyz_pointxyz" id "b3_method";
      method "footprint.bottomEdge" catalog "method_twopointline_linebetweenpoints" id "bottom01_method";
      method "footprint.rightEdge" catalog "method_twopointline_linebetweenpoints" id "bottom12_method";
      method "footprint.topEdge" catalog "method_twopointline_linebetweenpoints" id "bottom23_method";
      method "footprint.leftEdge" catalog "method_twopointline_linebetweenpoints" id "bottom30_method";
      method "top.baseLeft" catalog "method_pointxyz_pointxyz" id "t0_method";
      method "top.baseRight" catalog "method_pointxyz_pointxyz" id "t1_method";
      method "top.topRight" catalog "method_pointxyz_pointxyz" id "t2_method";
      method "top.topLeft" catalog "method_pointxyz_pointxyz" id "t3_method";
      method "top.bottomEdge" catalog "method_twopointline_linebetweenpoints" id "top01_method";
      method "top.rightEdge" catalog "method_twopointline_linebetweenpoints" id "top12_method";
      method "top.topEdge" catalog "method_twopointline_linebetweenpoints" id "top23_method";
      method "top.leftEdge" catalog "method_twopointline_linebetweenpoints" id "top30_method";
    }
    diagram {
      place axis_end_method x -650.0 y 310.0;
      place axis_start_method x -650.0 y 80.0;
      place b0_method x -650.0 y 540.0;
      place b1_method x -650.0 y 770.0;
      place b2_method x -650.0 y 1000.0;
      place b3_method x -650.0 y 1230.0;
      place bottom01_method x 170.0 y 260.0;
      place bottom12_method x 170.0 y 440.0;
      place bottom23_method x 170.0 y 620.0;
      place bottom30_method x 170.0 y 800.0;
      place realize_footprint x 500.0 y 75.0;
      place realize_top x 500.0 y 240.0;
      place reference_line_method x 170.0 y 80.0;
      place t0_method x -650.0 y 1460.0;
      place t1_method x -650.0 y 1690.0;
      place t2_method x -650.0 y 1920.0;
      place t3_method x -650.0 y 2150.0;
      place top01_method x 170.0 y 980.0;
      place top12_method x 170.0 y 1160.0;
      place top23_method x 170.0 y 1340.0;
      place top30_method x 170.0 y 1520.0;
      place vertical0_method x 170.0 y 1700.0;
      place vertical1_method x 170.0 y 1880.0;
      place vertical2_method x 170.0 y 2060.0;
      place vertical3_method x 170.0 y 2240.0;
      place wall_axis_end x -250.0 y 310.0;
      place wall_axis_length x -1962.668757605341 y -143.51309570326072;
      place wall_axis_start x -250.0 y 80.0;
      place wall_b0 x -250.0 y 540.0;
      place wall_b1 x -250.0 y 770.0;
      place wall_b2 x -250.0 y 1000.0;
      place wall_b3 x -250.0 y 1230.0;
      place wall_body x 130.0 y 2520.0;
      place wall_bottom01 x 510.0 y 260.0;
      place wall_bottom12 x 510.0 y 440.0;
      place wall_bottom23 x 510.0 y 620.0;
      place wall_bottom30 x 510.0 y 800.0;
      place wall_footprint x -250.0 y 2520.0;
      place wall_height x -2545.6378600823045 y 2244.835390946502;
      place wall_length x -1478.2520512263113 y 317.5631104130697;
      place wall_profile_center_x x -2756.076817558299 y 655.0411522633746;
      place wall_profile_center_y x -2712.537722908093 y 371.4197530864198;
      place wall_reference_line x 510.0 y 80.0;
      place wall_t0 x -250.0 y 1460.0;
      place wall_t1 x -250.0 y 1690.0;
      place wall_t2 x -250.0 y 1920.0;
      place wall_t3 x -250.0 y 2150.0;
      place wall_thickness x -2505.727023319616 y 1577.8532235939645;
      place wall_top x 130.0 y 2520.0;
      place wall_top01 x 510.0 y 980.0;
      place wall_top12 x 510.0 y 1160.0;
      place wall_top23 x 510.0 y 1340.0;
      place wall_top30 x 510.0 y 1520.0;
      place wall_vertical0 x 510.0 y 1700.0;
      place wall_vertical1 x 510.0 y 1880.0;
      place wall_vertical2 x 510.0 y 2060.0;
      place wall_vertical3 x 510.0 y 2240.0;
      place wall_wall_assembly x -250.0 y 2660.0;
      place wall_wall_skeleton x 510.0 y 2520.0;
    }
  }
}

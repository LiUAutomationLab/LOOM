MT RibFrame {
  descriptor { version "0.4"; usage Instance; designId "house"; componentId "rib_frame"; savedRevision 46; }
  naturalLanguage { summary "Residential shelter with a ribbed structural system and ribbed roof"; }
  configuration {
    parameter Length length default 6 m;
    parameter Length width default 4 m;
    parameter Length height default 3 m;
    parameter Ratio centre_y domain [0.0 , 1.0 ] default 0.5;
    parameter Ratio centre_z domain [0.0 , 1.0 ] default 0.5;
  }
  engineering {
    product product { label "Rib Structure House"; }
    function structural_support { label "Support loads and maintain shape"; }
    function weather_protection { label "Protect interior from weather"; }
    function enclosure { label "Define interior volume"; }
    component foundation { label "Foundation"; parent product; quantity 1; role "Base support for the structure"; functions [structural_support]; }
    component rib_frame { label "Rib Frame"; parent product; quantity 1; role "Primary vertical structural ribs"; functions [structural_support, enclosure]; geometry geometryObjects; }
    component rib_roof { label "Rib Roof"; parent product; quantity 1; role "Roof structure with ribbed profile"; functions [structural_support, weather_protection]; }
    component wall_panels { label "Wall Panels"; parent product; quantity 1; role "Enclosure surfaces between ribs"; functions [weather_protection, enclosure]; }
    relationship AttachedTo foundation_supports_rib_frame { from foundation; to rib_frame; role "Foundation supports the rib frame"; }
    relationship AttachedTo rib_frame_supports_rib_roof { from rib_frame; to rib_roof; role "Rib frame supports the rib roof"; }
    relationship AttachedTo wall_panels_attached_to_rib_frame { from wall_panels; to rib_frame; role "Wall panels are attached to the rib frame"; }
  }
  geometryObjects {

    conventions { lengthUnit m; angleUnit rad; handedness Right; }
    frame CoordinateFrame world {
      translation [0.0, 0.0, 0.0];
      rotation [0, 0, 0, 1];
      scale [1.0, 1.0, 1.0];
    }
    frame CoordinateFrame rib0_frame {
      parent world;
      translation [0.0, 0.0, 0.0];
      rotation [0, 0, 0, 1];
      scale [1.0, 1.0, 1.0];
    }
    frame CoordinateFrame rib1_frame {
      parent world;
      translation [configuration.length * 1.0 / 6.0, 0.0, 0.0];
      rotation [0, 0, 0, 1];
      scale [1.0, 1.0, 1.0];
    }
    frame CoordinateFrame rib2_frame {
      parent world;
      translation [configuration.length * 2.0 / 6.0, 0.0, 0.0];
      rotation [0, 0, 0, 1];
      scale [1.0, 1.0, 1.0];
    }
    frame CoordinateFrame rib3_frame {
      parent world;
      translation [configuration.length * 3.0 / 6.0, 0.0, 0.0];
      rotation [0, 0, 0, 1];
      scale [1.0, 1.0, 1.0];
    }
    frame CoordinateFrame rib4_frame {
      parent world;
      translation [configuration.length * 4.0 / 6.0, 0.0, 0.0];
      rotation [0, 0, 0, 1];
      scale [1.0, 1.0, 1.0];
    }
    frame CoordinateFrame rib5_frame {
      parent world;
      translation [configuration.length * 5.0 / 6.0, 0.0, 0.0];
      rotation [0, 0, 0, 1];
      scale [1.0, 1.0, 1.0];
    }
    frame CoordinateFrame rib6_frame {
      parent world;
      translation [configuration.length * 6.0 / 6.0, 0.0, 0.0];
      rotation [0, 0, 0, 1];
      scale [1.0, 1.0, 1.0];
    }
    object Profile rib0 {
      owner rib_frame; label "Rib 1"; origin Derived; state Resolved; frame rib0_frame;
    }
    object Profile rib1 {
      owner rib_frame; label "Rib 2"; origin Derived; state Resolved; frame rib1_frame;
    }
    object Profile rib2 {
      owner rib_frame; label "Rib 3"; origin Derived; state Resolved; frame rib2_frame;
    }
    object Profile rib3 {
      owner rib_frame; label "Rib 4"; origin Derived; state Resolved; frame rib3_frame;
    }
    object Profile rib4 {
      owner rib_frame; label "Rib 5"; origin Derived; state Resolved; frame rib4_frame;
    }
    object Profile rib5 {
      owner rib_frame; label "Rib 6"; origin Derived; state Resolved; frame rib5_frame;
    }
    object Profile rib6 {
      owner rib_frame; label "Rib 7"; origin Derived; state Resolved; frame rib6_frame;
    }
    object Line rail1_baseLeft {
      owner rib_frame; label "Rail1 Base Left"; origin Derived; state Resolved; frame world;
    }
    object Line rail1_baseRight {
      owner rib_frame; label "Rail1 Base Right"; origin Derived; state Resolved; frame world;
    }
    object Line rail1_topRight {
      owner rib_frame; label "Rail1 Top Right"; origin Derived; state Resolved; frame world;
    }
    object Line rail1_topLeft {
      owner rib_frame; label "Rail1 Top Left"; origin Derived; state Resolved; frame world;
    }
    object Line rail2_baseLeft {
      owner rib_frame; label "Rail2 Base Left"; origin Derived; state Resolved; frame world;
    }
    object Line rail2_baseRight {
      owner rib_frame; label "Rail2 Base Right"; origin Derived; state Resolved; frame world;
    }
    object Line rail2_topRight {
      owner rib_frame; label "Rail2 Top Right"; origin Derived; state Resolved; frame world;
    }
    object Line rail2_topLeft {
      owner rib_frame; label "Rail2 Top Left"; origin Derived; state Resolved; frame world;
    }
    object Line rail3_baseLeft {
      owner rib_frame; label "Rail3 Base Left"; origin Derived; state Resolved; frame world;
    }
    object Line rail3_baseRight {
      owner rib_frame; label "Rail3 Base Right"; origin Derived; state Resolved; frame world;
    }
    object Line rail3_topRight {
      owner rib_frame; label "Rail3 Top Right"; origin Derived; state Resolved; frame world;
    }
    object Line rail3_topLeft {
      owner rib_frame; label "Rail3 Top Left"; origin Derived; state Resolved; frame world;
    }
    object Line rail4_baseLeft {
      owner rib_frame; label "Rail4 Base Left"; origin Derived; state Resolved; frame world;
    }
    object Line rail4_baseRight {
      owner rib_frame; label "Rail4 Base Right"; origin Derived; state Resolved; frame world;
    }
    object Line rail4_topRight {
      owner rib_frame; label "Rail4 Top Right"; origin Derived; state Resolved; frame world;
    }
    object Line rail4_topLeft {
      owner rib_frame; label "Rail4 Top Left"; origin Derived; state Resolved; frame world;
    }
    object Line rail5_baseLeft {
      owner rib_frame; label "Rail5 Base Left"; origin Derived; state Resolved; frame world;
    }
    object Line rail5_baseRight {
      owner rib_frame; label "Rail5 Base Right"; origin Derived; state Resolved; frame world;
    }
    object Line rail5_topRight {
      owner rib_frame; label "Rail5 Top Right"; origin Derived; state Resolved; frame world;
    }
    object Line rail5_topLeft {
      owner rib_frame; label "Rail5 Top Left"; origin Derived; state Resolved; frame world;
    }
    object GeometricAssembly frameAssembly {
      owner rib_frame; label "Frame Assembly"; origin Derived; state Resolved; frame world;
      members [rib0, rib1, rib2, rib3, rib4, rib5, rib6, rail_group.rail0_baseLeft, rail_group.rail0_baseRight, rail_group.rail0_topRight, rail_group.rail0_topLeft, rail1_baseLeft, rail1_baseRight, rail1_topRight, rail1_topLeft, rail2_baseLeft, rail2_baseRight, rail2_topRight, rail2_topLeft, rail3_baseLeft, rail3_baseRight, rail3_topRight, rail3_topLeft, rail4_baseLeft, rail4_baseRight, rail4_topRight, rail4_topLeft, rail5_baseLeft, rail5_baseRight, rail5_topRight, rail5_topLeft];
    }
    object GeometricAssembly rail_group {
      owner rib_frame; label "RailGroup"; origin Derived; state Resolved; frame world;
    }
    relationships {
    }
  }
  geometryMethods {

    geometryObjects.rib0 = module Geometry.Profiles.RectangleProfile2 {
      plane = "YZ";
      lx = 0.0;
      ly = configuration.width;
      lz = configuration.height;
      cx = 0.0;
      cy = configuration.centre_y;
      cz = configuration.centre_z;
    };
    geometryObjects.rib1 = module Geometry.Profiles.RectangleProfile2 {
      plane = "YZ";
      lx = 0.0;
      ly = configuration.width;
      lz = configuration.height;
      cx = 0.0;
      cy = configuration.centre_y;
      cz = configuration.centre_z;
    };
    geometryObjects.rib2 = module Geometry.Profiles.RectangleProfile2 {
      plane = "YZ";
      lx = 0.0;
      ly = configuration.width;
      lz = configuration.height;
      cx = 0.0;
      cy = configuration.centre_y;
      cz = configuration.centre_z;
    };
    geometryObjects.rib3 = module Geometry.Profiles.RectangleProfile2 {
      plane = "YZ";
      lx = 0.0;
      ly = configuration.width;
      lz = configuration.height;
      cx = 0.0;
      cy = configuration.centre_y;
      cz = configuration.centre_z;
    };
    geometryObjects.rib4 = module Geometry.Profiles.RectangleProfile2 {
      plane = "YZ";
      lx = 0.0;
      ly = configuration.width;
      lz = configuration.height;
      cx = 0.0;
      cy = configuration.centre_y;
      cz = configuration.centre_z;
    };
    geometryObjects.rib5 = module Geometry.Profiles.RectangleProfile2 {
      plane = "YZ";
      lx = 0.0;
      ly = configuration.width;
      lz = configuration.height;
      cx = 0.0;
      cy = configuration.centre_y;
      cz = configuration.centre_z;
    };
    geometryObjects.rib6 = module Geometry.Profiles.RectangleProfile2 {
      plane = "YZ";
      lx = 0.0;
      ly = configuration.width;
      lz = configuration.height;
      cx = 0.0;
      cy = configuration.centre_y;
      cz = configuration.centre_z;
    };
    geometryObjects.rail1_baseLeft = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.rib1.baseLeft;
      endPoint = geometryObjects.rib2.baseLeft;
    };
    geometryObjects.rail1_baseRight = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.rib1.baseRight;
      endPoint = geometryObjects.rib2.baseRight;
    };
    geometryObjects.rail1_topRight = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.rib1.topRight;
      endPoint = geometryObjects.rib2.topRight;
    };
    geometryObjects.rail1_topLeft = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.rib1.topLeft;
      endPoint = geometryObjects.rib2.topLeft;
    };
    geometryObjects.rail2_baseLeft = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.rib2.baseLeft;
      endPoint = geometryObjects.rib3.baseLeft;
    };
    geometryObjects.rail2_baseRight = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.rib2.baseRight;
      endPoint = geometryObjects.rib3.baseRight;
    };
    geometryObjects.rail2_topRight = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.rib2.topRight;
      endPoint = geometryObjects.rib3.topRight;
    };
    geometryObjects.rail2_topLeft = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.rib2.topLeft;
      endPoint = geometryObjects.rib3.topLeft;
    };
    geometryObjects.rail3_baseLeft = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.rib3.baseLeft;
      endPoint = geometryObjects.rib4.baseLeft;
    };
    geometryObjects.rail3_baseRight = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.rib3.baseRight;
      endPoint = geometryObjects.rib4.baseRight;
    };
    geometryObjects.rail3_topRight = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.rib3.topRight;
      endPoint = geometryObjects.rib4.topRight;
    };
    geometryObjects.rail3_topLeft = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.rib3.topLeft;
      endPoint = geometryObjects.rib4.topLeft;
    };
    geometryObjects.rail4_baseLeft = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.rib4.baseLeft;
      endPoint = geometryObjects.rib5.baseLeft;
    };
    geometryObjects.rail4_baseRight = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.rib4.baseRight;
      endPoint = geometryObjects.rib5.baseRight;
    };
    geometryObjects.rail4_topRight = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.rib4.topRight;
      endPoint = geometryObjects.rib5.topRight;
    };
    geometryObjects.rail4_topLeft = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.rib4.topLeft;
      endPoint = geometryObjects.rib5.topLeft;
    };
    geometryObjects.rail5_baseLeft = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.rib5.baseLeft;
      endPoint = geometryObjects.rib6.baseLeft;
    };
    geometryObjects.rail5_baseRight = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.rib5.baseRight;
      endPoint = geometryObjects.rib6.baseRight;
    };
    geometryObjects.rail5_topRight = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.rib5.topRight;
      endPoint = geometryObjects.rib6.topRight;
    };
    geometryObjects.rail5_topLeft = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.rib5.topLeft;
      endPoint = geometryObjects.rib6.topLeft;
    };
    geometryObjects.rail_group = module Sandbox.house.Components.RailGroup {
      input_rib0_base_left = geometryObjects.rib0.baseLeft;
      input_rib0_base_right = geometryObjects.rib0.baseRight;
      input_rib0_top_left = geometryObjects.rib0.topLeft;
      input_rib0_top_right = geometryObjects.rib0.topRight;
      input_rib1_base_left = geometryObjects.rib1.baseLeft;
      input_rib1_base_right = geometryObjects.rib1.baseRight;
      input_rib1_top_left = geometryObjects.rib1.topLeft;
      input_rib1_top_right = geometryObjects.rib1.topRight;
    };
  }
  annotation {




    diagram {
      place make_rib_frame_section_1_base_left_point x -650 y 80;
      place make_rib_frame_section_1_base_left_to_base_right x 170 y 4400;
      place make_rib_frame_section_1_base_left_to_top_left x 170 y 4940;
      place make_rib_frame_section_1_base_right_point x -650 y 310;
      place make_rib_frame_section_1_base_right_to_top_right x 170 y 4580;
      place make_rib_frame_section_1_top_left_point x -650 y 770;
      place make_rib_frame_section_1_top_left_to_top_right x 170 y 4760;
      place make_rib_frame_section_1_top_right_point x -650 y 540;
      place make_rib_frame_section_2_base_left_point x -650 y 1000;
      place make_rib_frame_section_2_base_left_rail x 170 y 80;
      place make_rib_frame_section_2_base_left_to_base_right x 170 y 5120;
      place make_rib_frame_section_2_base_left_to_top_left x 170 y 5660;
      place make_rib_frame_section_2_base_right_point x -650 y 1230;
      place make_rib_frame_section_2_base_right_rail x 170 y 260;
      place make_rib_frame_section_2_base_right_to_top_right x 170 y 5300;
      place make_rib_frame_section_2_top_left_point x -650 y 1690;
      place make_rib_frame_section_2_top_left_rail x 170 y 620;
      place make_rib_frame_section_2_top_left_to_top_right x 170 y 5480;
      place make_rib_frame_section_2_top_right_point x -650 y 1460;
      place make_rib_frame_section_2_top_right_rail x 170 y 440;
      place make_rib_frame_section_3_base_left_point x -650 y 1920;
      place make_rib_frame_section_3_base_left_rail x 170 y 800;
      place make_rib_frame_section_3_base_left_to_base_right x 170 y 5840;
      place make_rib_frame_section_3_base_left_to_top_left x 170 y 6380;
      place make_rib_frame_section_3_base_right_point x -650 y 2150;
      place make_rib_frame_section_3_base_right_rail x 170 y 980;
      place make_rib_frame_section_3_base_right_to_top_right x 170 y 6020;
      place make_rib_frame_section_3_top_left_point x -650 y 2610;
      place make_rib_frame_section_3_top_left_rail x 170 y 1340;
      place make_rib_frame_section_3_top_left_to_top_right x 170 y 6200;
      place make_rib_frame_section_3_top_right_point x -650 y 2380;
      place make_rib_frame_section_3_top_right_rail x 170 y 1160;
      place make_rib_frame_section_4_base_left_point x -650 y 2840;
      place make_rib_frame_section_4_base_left_rail x 170 y 1520;
      place make_rib_frame_section_4_base_left_to_base_right x 170 y 6560;
      place make_rib_frame_section_4_base_left_to_top_left x 170 y 7100;
      place make_rib_frame_section_4_base_right_point x -650 y 3070;
      place make_rib_frame_section_4_base_right_rail x 170 y 1700;
      place make_rib_frame_section_4_base_right_to_top_right x 170 y 6740;
      place make_rib_frame_section_4_top_left_point x -650 y 3530;
      place make_rib_frame_section_4_top_left_rail x 170 y 2060;
      place make_rib_frame_section_4_top_left_to_top_right x 170 y 6920;
      place make_rib_frame_section_4_top_right_point x -650 y 3300;
      place make_rib_frame_section_4_top_right_rail x 170 y 1880;
      place make_rib_frame_section_5_base_left_point x -650 y 3760;
      place make_rib_frame_section_5_base_left_rail x 170 y 2240;
      place make_rib_frame_section_5_base_left_to_base_right x 170 y 7280;
      place make_rib_frame_section_5_base_left_to_top_left x 170 y 7820;
      place make_rib_frame_section_5_base_right_point x -650 y 3990;
      place make_rib_frame_section_5_base_right_rail x 170 y 2420;
      place make_rib_frame_section_5_base_right_to_top_right x 170 y 7460;
      place make_rib_frame_section_5_top_left_point x -650 y 4450;
      place make_rib_frame_section_5_top_left_rail x 170 y 2780;
      place make_rib_frame_section_5_top_left_to_top_right x 170 y 7640;
      place make_rib_frame_section_5_top_right_point x -650 y 4220;
      place make_rib_frame_section_5_top_right_rail x 170 y 2600;
      place make_rib_frame_section_6_base_left_point x -650 y 4680;
      place make_rib_frame_section_6_base_left_rail x 170 y 2960;
      place make_rib_frame_section_6_base_left_to_base_right x 170 y 8000;
      place make_rib_frame_section_6_base_left_to_top_left x 170 y 8540;
      place make_rib_frame_section_6_base_right_point x -650 y 4910;
      place make_rib_frame_section_6_base_right_rail x 170 y 3140;
      place make_rib_frame_section_6_base_right_to_top_right x 170 y 8180;
      place make_rib_frame_section_6_top_left_point x -650 y 5370;
      place make_rib_frame_section_6_top_left_rail x 170 y 3500;
      place make_rib_frame_section_6_top_left_to_top_right x 170 y 8360;
      place make_rib_frame_section_6_top_right_point x -650 y 5140;
      place make_rib_frame_section_6_top_right_rail x 170 y 3320;
      place make_rib_frame_section_7_base_left_point x -650 y 5600;
      place make_rib_frame_section_7_base_left_rail x 170 y 3680;
      place make_rib_frame_section_7_base_left_to_base_right x 170 y 8720;
      place make_rib_frame_section_7_base_left_to_top_left x 170 y 9260;
      place make_rib_frame_section_7_base_right_point x -650 y 5830;
      place make_rib_frame_section_7_base_right_rail x 170 y 3860;
      place make_rib_frame_section_7_base_right_to_top_right x 170 y 8900;
      place make_rib_frame_section_7_top_left_point x -650 y 6290;
      place make_rib_frame_section_7_top_left_rail x 170 y 4220;
      place make_rib_frame_section_7_top_left_to_top_right x 170 y 9080;
      place make_rib_frame_section_7_top_right_point x -650 y 6060;
      place make_rib_frame_section_7_top_right_rail x 170 y 4040;
      place realize_rib0 x 500 y 75;
      place realize_rib1 x 500 y 240;
      place realize_rib2 x 500 y 405;
      place realize_rib3 x 500 y 570;
      place realize_rib4 x 500 y 735;
      place realize_rib5 x 500 y 900;
      place realize_rib6 x 500 y 1065;
      place rib_frame_centre_y x -1000 y 470;
      place rib_frame_centre_z x -1000 y 600;
      place rib_frame_height x -1000 y 340;
      place rib_frame_length x -1000 y 80;
      place rib_frame_rib0 x -250 y 9540;
      place rib_frame_rib1 x 130 y 9540;
      place rib_frame_rib2 x 510 y 9540;
      place rib_frame_rib3 x -250 y 9680;
      place rib_frame_rib4 x 130 y 9680;
      place rib_frame_rib5 x 510 y 9680;
      place rib_frame_rib6 x -250 y 9820;
      place rib_frame_section_1_base_left_point x -250 y 80;
      place rib_frame_section_1_base_left_to_base_right x 510 y 4400;
      place rib_frame_section_1_base_left_to_top_left x 510 y 4940;
      place rib_frame_section_1_base_right_point x -250 y 310;
      place rib_frame_section_1_base_right_to_top_right x 510 y 4580;
      place rib_frame_section_1_top_left_point x -250 y 770;
      place rib_frame_section_1_top_left_to_top_right x 510 y 4760;
      place rib_frame_section_1_top_right_point x -250 y 540;
      place rib_frame_section_2_base_left_point x -250 y 1000;
      place rib_frame_section_2_base_left_rail x 510 y 80;
      place rib_frame_section_2_base_left_to_base_right x 510 y 5120;
      place rib_frame_section_2_base_left_to_top_left x 510 y 5660;
      place rib_frame_section_2_base_right_point x -250 y 1230;
      place rib_frame_section_2_base_right_rail x 510 y 260;
      place rib_frame_section_2_base_right_to_top_right x 510 y 5300;
      place rib_frame_section_2_top_left_point x -250 y 1690;
      place rib_frame_section_2_top_left_rail x 510 y 620;
      place rib_frame_section_2_top_left_to_top_right x 510 y 5480;
      place rib_frame_section_2_top_right_point x -250 y 1460;
      place rib_frame_section_2_top_right_rail x 510 y 440;
      place rib_frame_section_3_base_left_point x -250 y 1920;
      place rib_frame_section_3_base_left_rail x 510 y 800;
      place rib_frame_section_3_base_left_to_base_right x 510 y 5840;
      place rib_frame_section_3_base_left_to_top_left x 510 y 6380;
      place rib_frame_section_3_base_right_point x -250 y 2150;
      place rib_frame_section_3_base_right_rail x 510 y 980;
      place rib_frame_section_3_base_right_to_top_right x 510 y 6020;
      place rib_frame_section_3_top_left_point x -250 y 2610;
      place rib_frame_section_3_top_left_rail x 510 y 1340;
      place rib_frame_section_3_top_left_to_top_right x 510 y 6200;
      place rib_frame_section_3_top_right_point x -250 y 2380;
      place rib_frame_section_3_top_right_rail x 510 y 1160;
      place rib_frame_section_4_base_left_point x -250 y 2840;
      place rib_frame_section_4_base_left_rail x 510 y 1520;
      place rib_frame_section_4_base_left_to_base_right x 510 y 6560;
      place rib_frame_section_4_base_left_to_top_left x 510 y 7100;
      place rib_frame_section_4_base_right_point x -250 y 3070;
      place rib_frame_section_4_base_right_rail x 510 y 1700;
      place rib_frame_section_4_base_right_to_top_right x 510 y 6740;
      place rib_frame_section_4_top_left_point x -250 y 3530;
      place rib_frame_section_4_top_left_rail x 510 y 2060;
      place rib_frame_section_4_top_left_to_top_right x 510 y 6920;
      place rib_frame_section_4_top_right_point x -250 y 3300;
      place rib_frame_section_4_top_right_rail x 510 y 1880;
      place rib_frame_section_5_base_left_point x -250 y 3760;
      place rib_frame_section_5_base_left_rail x 510 y 2240;
      place rib_frame_section_5_base_left_to_base_right x 510 y 7280;
      place rib_frame_section_5_base_left_to_top_left x 510 y 7820;
      place rib_frame_section_5_base_right_point x -250 y 3990;
      place rib_frame_section_5_base_right_rail x 510 y 2420;
      place rib_frame_section_5_base_right_to_top_right x 510 y 7460;
      place rib_frame_section_5_top_left_point x -250 y 4450;
      place rib_frame_section_5_top_left_rail x 510 y 2780;
      place rib_frame_section_5_top_left_to_top_right x 510 y 7640;
      place rib_frame_section_5_top_right_point x -250 y 4220;
      place rib_frame_section_5_top_right_rail x 510 y 2600;
      place rib_frame_section_6_base_left_point x -250 y 4680;
      place rib_frame_section_6_base_left_rail x 510 y 2960;
      place rib_frame_section_6_base_left_to_base_right x 510 y 8000;
      place rib_frame_section_6_base_left_to_top_left x 510 y 8540;
      place rib_frame_section_6_base_right_point x -250 y 4910;
      place rib_frame_section_6_base_right_rail x 510 y 3140;
      place rib_frame_section_6_base_right_to_top_right x 510 y 8180;
      place rib_frame_section_6_top_left_point x -250 y 5370;
      place rib_frame_section_6_top_left_rail x 510 y 3500;
      place rib_frame_section_6_top_left_to_top_right x 510 y 8360;
      place rib_frame_section_6_top_right_point x -250 y 5140;
      place rib_frame_section_6_top_right_rail x 510 y 3320;
      place rib_frame_section_7_base_left_point x -250 y 5600;
      place rib_frame_section_7_base_left_rail x 510 y 3680;
      place rib_frame_section_7_base_left_to_base_right x 510 y 8720;
      place rib_frame_section_7_base_left_to_top_left x 510 y 9260;
      place rib_frame_section_7_base_right_point x -250 y 5830;
      place rib_frame_section_7_base_right_rail x 510 y 3860;
      place rib_frame_section_7_base_right_to_top_right x 510 y 8900;
      place rib_frame_section_7_top_left_point x -250 y 6290;
      place rib_frame_section_7_top_left_rail x 510 y 4220;
      place rib_frame_section_7_top_left_to_top_right x 510 y 9080;
      place rib_frame_section_7_top_right_point x -250 y 6060;
      place rib_frame_section_7_top_right_rail x 510 y 4040;
      place rib_frame_structural_assembly x 831.1111111111111 y 41.66666666666667;
      place rib_frame_width x -1000 y 210;
    
      place "@view/%5B%22%22%2Cfalse%2C%22rib_frame_rail_group%22%5D" x 1478 y 1449.9999999999993;
    }
    identities {
      object "rib0" id "rib_frame_rib0";
      object "rib1" id "rib_frame_rib1";
      object "rib2" id "rib_frame_rib2";
      object "rib3" id "rib_frame_rib3";
      object "rib4" id "rib_frame_rib4";
      object "rib5" id "rib_frame_rib5";
      object "rib6" id "rib_frame_rib6";
      object "rail_group.rail0_baseLeft" id "rib_frame_section_2_base_left_rail";
      object "rail_group.rail0_baseRight" id "rib_frame_section_2_base_right_rail";
      object "rail_group.rail0_topRight" id "rib_frame_section_2_top_right_rail";
      object "rail_group.rail0_topLeft" id "rib_frame_section_2_top_left_rail";
      object "rail1_baseLeft" id "rib_frame_section_3_base_left_rail";
      object "rail1_baseRight" id "rib_frame_section_3_base_right_rail";
      object "rail1_topRight" id "rib_frame_section_3_top_right_rail";
      object "rail1_topLeft" id "rib_frame_section_3_top_left_rail";
      object "rail2_baseLeft" id "rib_frame_section_4_base_left_rail";
      object "rail2_baseRight" id "rib_frame_section_4_base_right_rail";
      object "rail2_topRight" id "rib_frame_section_4_top_right_rail";
      object "rail2_topLeft" id "rib_frame_section_4_top_left_rail";
      object "rail3_baseLeft" id "rib_frame_section_5_base_left_rail";
      object "rail3_baseRight" id "rib_frame_section_5_base_right_rail";
      object "rail3_topRight" id "rib_frame_section_5_top_right_rail";
      object "rail3_topLeft" id "rib_frame_section_5_top_left_rail";
      object "rail4_baseLeft" id "rib_frame_section_6_base_left_rail";
      object "rail4_baseRight" id "rib_frame_section_6_base_right_rail";
      object "rail4_topRight" id "rib_frame_section_6_top_right_rail";
      object "rail4_topLeft" id "rib_frame_section_6_top_left_rail";
      object "rail5_baseLeft" id "rib_frame_section_7_base_left_rail";
      object "rail5_baseRight" id "rib_frame_section_7_base_right_rail";
      object "rail5_topRight" id "rib_frame_section_7_top_right_rail";
      object "rail5_topLeft" id "rib_frame_section_7_top_left_rail";
      object "frameAssembly" id "rib_frame_structural_assembly";
      object "rib0.baseLeft" id "rib_frame_section_1_base_left_point";
      object "rib0.baseRight" id "rib_frame_section_1_base_right_point";
      object "rib0.topRight" id "rib_frame_section_1_top_right_point";
      object "rib0.topLeft" id "rib_frame_section_1_top_left_point";
      object "rib0.bottomEdge" id "rib_frame_section_1_base_left_to_base_right";
      object "rib0.rightEdge" id "rib_frame_section_1_base_right_to_top_right";
      object "rib0.topEdge" id "rib_frame_section_1_top_left_to_top_right";
      object "rib0.leftEdge" id "rib_frame_section_1_base_left_to_top_left";
      object "rib1.baseLeft" id "rib_frame_section_2_base_left_point";
      object "rib1.baseRight" id "rib_frame_section_2_base_right_point";
      object "rib1.topRight" id "rib_frame_section_2_top_right_point";
      object "rib1.topLeft" id "rib_frame_section_2_top_left_point";
      object "rib1.bottomEdge" id "rib_frame_section_2_base_left_to_base_right";
      object "rib1.rightEdge" id "rib_frame_section_2_base_right_to_top_right";
      object "rib1.topEdge" id "rib_frame_section_2_top_left_to_top_right";
      object "rib1.leftEdge" id "rib_frame_section_2_base_left_to_top_left";
      object "rib2.baseLeft" id "rib_frame_section_3_base_left_point";
      object "rib2.baseRight" id "rib_frame_section_3_base_right_point";
      object "rib2.topRight" id "rib_frame_section_3_top_right_point";
      object "rib2.topLeft" id "rib_frame_section_3_top_left_point";
      object "rib2.bottomEdge" id "rib_frame_section_3_base_left_to_base_right";
      object "rib2.rightEdge" id "rib_frame_section_3_base_right_to_top_right";
      object "rib2.topEdge" id "rib_frame_section_3_top_left_to_top_right";
      object "rib2.leftEdge" id "rib_frame_section_3_base_left_to_top_left";
      object "rib3.baseLeft" id "rib_frame_section_4_base_left_point";
      object "rib3.baseRight" id "rib_frame_section_4_base_right_point";
      object "rib3.topRight" id "rib_frame_section_4_top_right_point";
      object "rib3.topLeft" id "rib_frame_section_4_top_left_point";
      object "rib3.bottomEdge" id "rib_frame_section_4_base_left_to_base_right";
      object "rib3.rightEdge" id "rib_frame_section_4_base_right_to_top_right";
      object "rib3.topEdge" id "rib_frame_section_4_top_left_to_top_right";
      object "rib3.leftEdge" id "rib_frame_section_4_base_left_to_top_left";
      object "rib4.baseLeft" id "rib_frame_section_5_base_left_point";
      object "rib4.baseRight" id "rib_frame_section_5_base_right_point";
      object "rib4.topRight" id "rib_frame_section_5_top_right_point";
      object "rib4.topLeft" id "rib_frame_section_5_top_left_point";
      object "rib4.bottomEdge" id "rib_frame_section_5_base_left_to_base_right";
      object "rib4.rightEdge" id "rib_frame_section_5_base_right_to_top_right";
      object "rib4.topEdge" id "rib_frame_section_5_top_left_to_top_right";
      object "rib4.leftEdge" id "rib_frame_section_5_base_left_to_top_left";
      object "rib5.baseLeft" id "rib_frame_section_6_base_left_point";
      object "rib5.baseRight" id "rib_frame_section_6_base_right_point";
      object "rib5.topRight" id "rib_frame_section_6_top_right_point";
      object "rib5.topLeft" id "rib_frame_section_6_top_left_point";
      object "rib5.bottomEdge" id "rib_frame_section_6_base_left_to_base_right";
      object "rib5.rightEdge" id "rib_frame_section_6_base_right_to_top_right";
      object "rib5.topEdge" id "rib_frame_section_6_top_left_to_top_right";
      object "rib5.leftEdge" id "rib_frame_section_6_base_left_to_top_left";
      object "rib6.baseLeft" id "rib_frame_section_7_base_left_point";
      object "rib6.baseRight" id "rib_frame_section_7_base_right_point";
      object "rib6.topRight" id "rib_frame_section_7_top_right_point";
      object "rib6.topLeft" id "rib_frame_section_7_top_left_point";
      object "rib6.bottomEdge" id "rib_frame_section_7_base_left_to_base_right";
      object "rib6.rightEdge" id "rib_frame_section_7_base_right_to_top_right";
      object "rib6.topEdge" id "rib_frame_section_7_top_left_to_top_right";
      object "rib6.leftEdge" id "rib_frame_section_7_base_left_to_top_left";
      object "rail_group" id "rib_frame_rail_group";
      parameter "length" id "rib_frame_length";
      parameter "width" id "rib_frame_width";
      parameter "height" id "rib_frame_height";
      parameter "centre_y" id "rib_frame_centre_y";
      parameter "centre_z" id "rib_frame_centre_z";
      frame "world" id "rib_frame_world";
      frame "rib0_frame" id "rib_frame_rib0_frame";
      frame "rib1_frame" id "rib_frame_rib1_frame";
      frame "rib2_frame" id "rib_frame_rib2_frame";
      frame "rib3_frame" id "rib_frame_rib3_frame";
      frame "rib4_frame" id "rib_frame_rib4_frame";
      frame "rib5_frame" id "rib_frame_rib5_frame";
      frame "rib6_frame" id "rib_frame_rib6_frame";
      method "rib0" catalog "method_rectangleprofile2_compositepointline" id "realize_rib0";
      method "rib1" catalog "method_rectangleprofile2_compositepointline" id "realize_rib1";
      method "rib2" catalog "method_rectangleprofile2_compositepointline" id "realize_rib2";
      method "rib3" catalog "method_rectangleprofile2_compositepointline" id "realize_rib3";
      method "rib4" catalog "method_rectangleprofile2_compositepointline" id "realize_rib4";
      method "rib5" catalog "method_rectangleprofile2_compositepointline" id "realize_rib5";
      method "rib6" catalog "method_rectangleprofile2_compositepointline" id "realize_rib6";
      method "rail_group.rail0_baseLeft" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_2_base_left_rail";
      method "rail_group.rail0_baseRight" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_2_base_right_rail";
      method "rail_group.rail0_topRight" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_2_top_right_rail";
      method "rail_group.rail0_topLeft" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_2_top_left_rail";
      method "rail1_baseLeft" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_3_base_left_rail";
      method "rail1_baseRight" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_3_base_right_rail";
      method "rail1_topRight" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_3_top_right_rail";
      method "rail1_topLeft" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_3_top_left_rail";
      method "rail2_baseLeft" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_4_base_left_rail";
      method "rail2_baseRight" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_4_base_right_rail";
      method "rail2_topRight" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_4_top_right_rail";
      method "rail2_topLeft" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_4_top_left_rail";
      method "rail3_baseLeft" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_5_base_left_rail";
      method "rail3_baseRight" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_5_base_right_rail";
      method "rail3_topRight" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_5_top_right_rail";
      method "rail3_topLeft" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_5_top_left_rail";
      method "rail4_baseLeft" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_6_base_left_rail";
      method "rail4_baseRight" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_6_base_right_rail";
      method "rail4_topRight" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_6_top_right_rail";
      method "rail4_topLeft" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_6_top_left_rail";
      method "rail5_baseLeft" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_7_base_left_rail";
      method "rail5_baseRight" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_7_base_right_rail";
      method "rail5_topRight" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_7_top_right_rail";
      method "rail5_topLeft" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_7_top_left_rail";
      method "rib0.baseLeft" catalog "method_pointxyz_pointxyz" id "make_rib_frame_section_1_base_left_point";
      method "rib0.baseRight" catalog "method_pointxyz_pointxyz" id "make_rib_frame_section_1_base_right_point";
      method "rib0.topRight" catalog "method_pointxyz_pointxyz" id "make_rib_frame_section_1_top_right_point";
      method "rib0.topLeft" catalog "method_pointxyz_pointxyz" id "make_rib_frame_section_1_top_left_point";
      method "rib0.bottomEdge" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_1_base_left_to_base_right";
      method "rib0.rightEdge" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_1_base_right_to_top_right";
      method "rib0.topEdge" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_1_top_left_to_top_right";
      method "rib0.leftEdge" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_1_base_left_to_top_left";
      method "rib1.baseLeft" catalog "method_pointxyz_pointxyz" id "make_rib_frame_section_2_base_left_point";
      method "rib1.baseRight" catalog "method_pointxyz_pointxyz" id "make_rib_frame_section_2_base_right_point";
      method "rib1.topRight" catalog "method_pointxyz_pointxyz" id "make_rib_frame_section_2_top_right_point";
      method "rib1.topLeft" catalog "method_pointxyz_pointxyz" id "make_rib_frame_section_2_top_left_point";
      method "rib1.bottomEdge" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_2_base_left_to_base_right";
      method "rib1.rightEdge" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_2_base_right_to_top_right";
      method "rib1.topEdge" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_2_top_left_to_top_right";
      method "rib1.leftEdge" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_2_base_left_to_top_left";
      method "rib2.baseLeft" catalog "method_pointxyz_pointxyz" id "make_rib_frame_section_3_base_left_point";
      method "rib2.baseRight" catalog "method_pointxyz_pointxyz" id "make_rib_frame_section_3_base_right_point";
      method "rib2.topRight" catalog "method_pointxyz_pointxyz" id "make_rib_frame_section_3_top_right_point";
      method "rib2.topLeft" catalog "method_pointxyz_pointxyz" id "make_rib_frame_section_3_top_left_point";
      method "rib2.bottomEdge" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_3_base_left_to_base_right";
      method "rib2.rightEdge" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_3_base_right_to_top_right";
      method "rib2.topEdge" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_3_top_left_to_top_right";
      method "rib2.leftEdge" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_3_base_left_to_top_left";
      method "rib3.baseLeft" catalog "method_pointxyz_pointxyz" id "make_rib_frame_section_4_base_left_point";
      method "rib3.baseRight" catalog "method_pointxyz_pointxyz" id "make_rib_frame_section_4_base_right_point";
      method "rib3.topRight" catalog "method_pointxyz_pointxyz" id "make_rib_frame_section_4_top_right_point";
      method "rib3.topLeft" catalog "method_pointxyz_pointxyz" id "make_rib_frame_section_4_top_left_point";
      method "rib3.bottomEdge" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_4_base_left_to_base_right";
      method "rib3.rightEdge" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_4_base_right_to_top_right";
      method "rib3.topEdge" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_4_top_left_to_top_right";
      method "rib3.leftEdge" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_4_base_left_to_top_left";
      method "rib4.baseLeft" catalog "method_pointxyz_pointxyz" id "make_rib_frame_section_5_base_left_point";
      method "rib4.baseRight" catalog "method_pointxyz_pointxyz" id "make_rib_frame_section_5_base_right_point";
      method "rib4.topRight" catalog "method_pointxyz_pointxyz" id "make_rib_frame_section_5_top_right_point";
      method "rib4.topLeft" catalog "method_pointxyz_pointxyz" id "make_rib_frame_section_5_top_left_point";
      method "rib4.bottomEdge" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_5_base_left_to_base_right";
      method "rib4.rightEdge" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_5_base_right_to_top_right";
      method "rib4.topEdge" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_5_top_left_to_top_right";
      method "rib4.leftEdge" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_5_base_left_to_top_left";
      method "rib5.baseLeft" catalog "method_pointxyz_pointxyz" id "make_rib_frame_section_6_base_left_point";
      method "rib5.baseRight" catalog "method_pointxyz_pointxyz" id "make_rib_frame_section_6_base_right_point";
      method "rib5.topRight" catalog "method_pointxyz_pointxyz" id "make_rib_frame_section_6_top_right_point";
      method "rib5.topLeft" catalog "method_pointxyz_pointxyz" id "make_rib_frame_section_6_top_left_point";
      method "rib5.bottomEdge" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_6_base_left_to_base_right";
      method "rib5.rightEdge" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_6_base_right_to_top_right";
      method "rib5.topEdge" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_6_top_left_to_top_right";
      method "rib5.leftEdge" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_6_base_left_to_top_left";
      method "rib6.baseLeft" catalog "method_pointxyz_pointxyz" id "make_rib_frame_section_7_base_left_point";
      method "rib6.baseRight" catalog "method_pointxyz_pointxyz" id "make_rib_frame_section_7_base_right_point";
      method "rib6.topRight" catalog "method_pointxyz_pointxyz" id "make_rib_frame_section_7_top_right_point";
      method "rib6.topLeft" catalog "method_pointxyz_pointxyz" id "make_rib_frame_section_7_top_left_point";
      method "rib6.bottomEdge" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_7_base_left_to_base_right";
      method "rib6.rightEdge" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_7_base_right_to_top_right";
      method "rib6.topEdge" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_7_top_left_to_top_right";
      method "rib6.leftEdge" catalog "method_twopointline_linebetweenpoints" id "make_rib_frame_section_7_base_left_to_top_left";
      method "rail_group" catalog "method_railgroup_compositepointline" id "rib_frame_rail_group_class";
    }
  }
}

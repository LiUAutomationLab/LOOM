MT RibFrameRectangles {
  descriptor { version "0.4"; usage Instance; source "ManualDemo"; }
  naturalLanguage { summary "Seven reusable rectangular ribs connected by four longitudinal rails."; concepts { Geometry.StructuralFrame; } }
  configuration {
    parameter Length length domain [1 mm, 1000000 mm] default 6000.0 mm;
    parameter Length width domain [1 mm, 1000000 mm] default 4000.0 mm;
    parameter Length height domain [1 mm, 1000000 mm] default 3000.0 mm;
    parameter Ratio centreY domain [0, 1] default 0.5;
    parameter Ratio centreZ domain [0, 1] default 0.5;
  }
  engineering {
    product structure { label "Rib Frame"; }
    component rib_frame { parent structure; quantity 1; label "Rib frame"; geometry frameAssembly; }
  }
  geometry {

    conventions { lengthUnit m; angleUnit rad; handedness Right; }
    frame CoordinateFrame world {
      translation [0.0, 0.0, 0.0];
      rotation [0.0, 0.0, 0.0, 1.0];
      scale [1.0, 1.0, 1.0];
    }
    module Geometry.Profiles.RectangleProfile2 rib0 {
      label "Rib 1";
      plane = "YZ";
      lx = 0.0;
      ly = configuration.width;
      lz = configuration.height;
      ox = 0.0;
      cx = 0.0;
      cy = configuration.centreY;
      cz = configuration.centreZ;
      oy = 0.0;
      oz = 0.0;
    };
    module Geometry.Profiles.RectangleProfile2 rib1 {
      label "Rib 2";
      plane = "YZ";
      lx = 0.0;
      ly = configuration.width;
      lz = configuration.height;
      ox = configuration.length * 1.0 / 6.0;
      cx = 0.0;
      cy = configuration.centreY;
      cz = configuration.centreZ;
      oy = 0.0;
      oz = 0.0;
    };
    module Geometry.Profiles.RectangleProfile2 rib2 {
      label "Rib 3";
      plane = "YZ";
      lx = 0.0;
      ly = configuration.width;
      lz = configuration.height;
      ox = configuration.length * 2.0 / 6.0;
      cx = 0.0;
      cy = configuration.centreY;
      cz = configuration.centreZ;
      oy = 0.0;
      oz = 0.0;
    };
    module Geometry.Profiles.RectangleProfile2 rib3 {
      label "Rib 4";
      plane = "YZ";
      lx = 0.0;
      ly = configuration.width;
      lz = configuration.height;
      ox = configuration.length * 3.0 / 6.0;
      cx = 0.0;
      cy = configuration.centreY;
      cz = configuration.centreZ;
      oy = 0.0;
      oz = 0.0;
    };
    module Geometry.Profiles.RectangleProfile2 rib4 {
      label "Rib 5";
      plane = "YZ";
      lx = 0.0;
      ly = configuration.width;
      lz = configuration.height;
      ox = configuration.length * 4.0 / 6.0;
      cx = 0.0;
      cy = configuration.centreY;
      cz = configuration.centreZ;
      oy = 0.0;
      oz = 0.0;
    };
    module Geometry.Profiles.RectangleProfile2 rib5 {
      label "Rib 6";
      plane = "YZ";
      lx = 0.0;
      ly = configuration.width;
      lz = configuration.height;
      ox = configuration.length * 5.0 / 6.0;
      cx = 0.0;
      cy = configuration.centreY;
      cz = configuration.centreZ;
      oy = 0.0;
      oz = 0.0;
    };
    module Geometry.Profiles.RectangleProfile2 rib6 {
      label "Rib 7";
      plane = "YZ";
      lx = 0.0;
      ly = configuration.width;
      lz = configuration.height;
      ox = configuration.length * 6.0 / 6.0;
      cx = 0.0;
      cy = configuration.centreY;
      cz = configuration.centreZ;
      oy = 0.0;
      oz = 0.0;
    };
    module Geometry.Curves.TwoPointLine rail0_baseLeft {
      label "Rail0 Base Left";
      startPoint = geometry.rib0.baseLeft;
      endPoint = geometry.rib1.baseLeft;
    };
    module Geometry.Curves.TwoPointLine rail0_baseRight {
      label "Rail0 Base Right";
      startPoint = geometry.rib0.baseRight;
      endPoint = geometry.rib1.baseRight;
    };
    module Geometry.Curves.TwoPointLine rail0_topRight {
      label "Rail0 Top Right";
      startPoint = geometry.rib0.topRight;
      endPoint = geometry.rib1.topRight;
    };
    module Geometry.Curves.TwoPointLine rail0_topLeft {
      label "Rail0 Top Left";
      startPoint = geometry.rib0.topLeft;
      endPoint = geometry.rib1.topLeft;
    };
    module Geometry.Curves.TwoPointLine rail1_baseLeft {
      label "Rail1 Base Left";
      startPoint = geometry.rib1.baseLeft;
      endPoint = geometry.rib2.baseLeft;
    };
    module Geometry.Curves.TwoPointLine rail1_baseRight {
      label "Rail1 Base Right";
      startPoint = geometry.rib1.baseRight;
      endPoint = geometry.rib2.baseRight;
    };
    module Geometry.Curves.TwoPointLine rail1_topRight {
      label "Rail1 Top Right";
      startPoint = geometry.rib1.topRight;
      endPoint = geometry.rib2.topRight;
    };
    module Geometry.Curves.TwoPointLine rail1_topLeft {
      label "Rail1 Top Left";
      startPoint = geometry.rib1.topLeft;
      endPoint = geometry.rib2.topLeft;
    };
    module Geometry.Curves.TwoPointLine rail2_baseLeft {
      label "Rail2 Base Left";
      startPoint = geometry.rib2.baseLeft;
      endPoint = geometry.rib3.baseLeft;
    };
    module Geometry.Curves.TwoPointLine rail2_baseRight {
      label "Rail2 Base Right";
      startPoint = geometry.rib2.baseRight;
      endPoint = geometry.rib3.baseRight;
    };
    module Geometry.Curves.TwoPointLine rail2_topRight {
      label "Rail2 Top Right";
      startPoint = geometry.rib2.topRight;
      endPoint = geometry.rib3.topRight;
    };
    module Geometry.Curves.TwoPointLine rail2_topLeft {
      label "Rail2 Top Left";
      startPoint = geometry.rib2.topLeft;
      endPoint = geometry.rib3.topLeft;
    };
    module Geometry.Curves.TwoPointLine rail3_baseLeft {
      label "Rail3 Base Left";
      startPoint = geometry.rib3.baseLeft;
      endPoint = geometry.rib4.baseLeft;
    };
    module Geometry.Curves.TwoPointLine rail3_baseRight {
      label "Rail3 Base Right";
      startPoint = geometry.rib3.baseRight;
      endPoint = geometry.rib4.baseRight;
    };
    module Geometry.Curves.TwoPointLine rail3_topRight {
      label "Rail3 Top Right";
      startPoint = geometry.rib3.topRight;
      endPoint = geometry.rib4.topRight;
    };
    module Geometry.Curves.TwoPointLine rail3_topLeft {
      label "Rail3 Top Left";
      startPoint = geometry.rib3.topLeft;
      endPoint = geometry.rib4.topLeft;
    };
    module Geometry.Curves.TwoPointLine rail4_baseLeft {
      label "Rail4 Base Left";
      startPoint = geometry.rib4.baseLeft;
      endPoint = geometry.rib5.baseLeft;
    };
    module Geometry.Curves.TwoPointLine rail4_baseRight {
      label "Rail4 Base Right";
      startPoint = geometry.rib4.baseRight;
      endPoint = geometry.rib5.baseRight;
    };
    module Geometry.Curves.TwoPointLine rail4_topRight {
      label "Rail4 Top Right";
      startPoint = geometry.rib4.topRight;
      endPoint = geometry.rib5.topRight;
    };
    module Geometry.Curves.TwoPointLine rail4_topLeft {
      label "Rail4 Top Left";
      startPoint = geometry.rib4.topLeft;
      endPoint = geometry.rib5.topLeft;
    };
    module Geometry.Assembly.GeometryGroup frameAssembly {
      label "Frame Assembly";
      members = [geometry.rib0, geometry.rib1, geometry.rib2, geometry.rib3, geometry.rib4, geometry.rib5, geometry.rib6, geometry.rail0_baseLeft, geometry.rail0_baseRight, geometry.rail0_topRight, geometry.rail0_topLeft, geometry.rail1_baseLeft, geometry.rail1_baseRight, geometry.rail1_topRight, geometry.rail1_topLeft, geometry.rail2_baseLeft, geometry.rail2_baseRight, geometry.rail2_topRight, geometry.rail2_topLeft, geometry.rail3_baseLeft, geometry.rail3_baseRight, geometry.rail3_topRight, geometry.rail3_topLeft, geometry.rail4_baseLeft, geometry.rail4_baseRight, geometry.rail4_topRight, geometry.rail4_topLeft, geometry.ds.rail5_base_left, geometry.ds.rail5_base_right, geometry.ds.rail5_top_right, geometry.ds.rail5_top_left];
    };
    module Geometry.Assembly.GeometryGroup ribgroup {
      label "Ribgroup";
      members = [geometry.ds.rail5_top_left, geometry.ds.rail5_top_right, geometry.ds.rail5_base_right, geometry.ds.rail5_base_left];
    };
    module Geometry.Assembly.GeometryGroup rgr {
      label "Rgr";
      members = [geometry.ds.rail5_top_left, geometry.ds.rail5_top_right, geometry.ds.rail5_base_right, geometry.ds.rail5_base_left];
    };
    module DescriptorReview.library.ds ds {
      label "ds";
      input_rib5_base_left = geometry.rib5.baseLeft;
      input_rib5_base_right = geometry.rib5.baseRight;
      input_rib5_top_left = geometry.rib5.topLeft;
      input_rib5_top_right = geometry.rib5.topRight;
      input_rib6_base_left = geometry.rib6.baseLeft;
      input_rib6_base_right = geometry.rib6.baseRight;
      input_rib6_top_left = geometry.rib6.topLeft;
      input_rib6_top_right = geometry.rib6.topRight;
    };
    relationships {
    }
  }

  annotation {



    diagram {

      place "@view/%5B%22%22%2Cfalse%2C%22rib_frame_rgr%22%5D" x 2275 y 464.9999999999999;
      place "@view/%5B%22%22%2Cfalse%2C%22rib_frame_ribgroup%22%5D" x 1156.9999999999998 y 173;

      place "@view/%5B%22%22%2Cfalse%2C%22rib_frame_frame_assembly%22%5D" x 1086.9999999999995 y -53.99999999999995;
    }
  }
}

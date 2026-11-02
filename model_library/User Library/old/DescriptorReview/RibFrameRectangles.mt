MT RibFrameRectangles {
  descriptor { version "0.4"; usage Instance; source "ManualDemo"; }
  naturalLanguage { summary "Seven reusable rectangular ribs connected by four longitudinal rails."; concepts { Geometry.StructuralFrame; } }
  configuration {
    parameter Length length domain [1 mm, 1000000 mm] default 8000 mm;
    parameter Length width domain [1 mm, 1000000 mm] default 4000 mm;
    parameter Length height domain [1 mm, 1000000 mm] default 3000 mm;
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
    module old.DescriptorReview.library.ds ds_reuse_1 {
      label "ds_reuse_1";
      input_rib5_base_left = geometry.rib0.baseLeft;
      input_rib6_base_left = geometry.rib1.baseLeft;
      input_rib5_base_right = geometry.rib0.baseRight;
      input_rib6_base_right = geometry.rib1.baseRight;
      input_rib5_top_left = geometry.rib0.topLeft;
      input_rib6_top_left = geometry.rib1.topLeft;
      input_rib5_top_right = geometry.rib0.topRight;
      input_rib6_top_right = geometry.rib1.topRight;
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
    module old.DescriptorReview.library.ds ds_reuse_3 {
      label "ds_reuse_3";
      input_rib5_base_left = geometry.rib2.baseLeft;
      input_rib6_base_left = geometry.rib3.baseLeft;
      input_rib5_base_right = geometry.rib2.baseRight;
      input_rib6_base_right = geometry.rib3.baseRight;
      input_rib5_top_left = geometry.rib2.topLeft;
      input_rib6_top_left = geometry.rib3.topLeft;
      input_rib5_top_right = geometry.rib2.topRight;
      input_rib6_top_right = geometry.rib3.topRight;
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
    module old.DescriptorReview.library.ds ds_reuse_5 {
      label "ds_reuse_5";
      input_rib5_base_left = geometry.rib4.baseLeft;
      input_rib6_base_left = geometry.rib5.baseLeft;
      input_rib5_base_right = geometry.rib4.baseRight;
      input_rib6_base_right = geometry.rib5.baseRight;
      input_rib5_top_left = geometry.rib4.topLeft;
      input_rib6_top_left = geometry.rib5.topLeft;
      input_rib5_top_right = geometry.rib4.topRight;
      input_rib6_top_right = geometry.rib5.topRight;
    };
    module Geometry.Assembly.GeometryGroup frameAssembly {
      label "Frame Assembly";
      members = [geometry.rib0, geometry.rib1, geometry.rib2, geometry.rib3, geometry.rib4, geometry.rib5, geometry.rib6, geometry.ds_reuse_1.rail5_base_left, geometry.ds_reuse_1.rail5_base_right, geometry.ds_reuse_1.rail5_top_right, geometry.ds_reuse_1.rail5_top_left, geometry.rail1_baseLeft, geometry.rail1_baseRight, geometry.rail1_topRight, geometry.rail1_topLeft, geometry.ds_reuse_3.rail5_base_left, geometry.ds_reuse_3.rail5_base_right, geometry.ds_reuse_3.rail5_top_right, geometry.ds_reuse_3.rail5_top_left, geometry.rail3_baseLeft, geometry.rail3_baseRight, geometry.rail3_topRight, geometry.rail3_topLeft, geometry.ds_reuse_5.rail5_base_left, geometry.ds_reuse_5.rail5_base_right, geometry.ds_reuse_5.rail5_top_right, geometry.ds_reuse_5.rail5_top_left, geometry.ds.rail5_base_left, geometry.ds.rail5_base_right, geometry.ds.rail5_top_right, geometry.ds.rail5_top_left];
    };
    module Geometry.Assembly.GeometryGroup ribgroup {
      label "Ribgroup";
      members = [geometry.ds.rail5_top_left, geometry.ds.rail5_top_right, geometry.ds.rail5_base_right, geometry.ds.rail5_base_left];
    };
    module Geometry.Assembly.GeometryGroup rgr {
      label "Rgr";
      members = [geometry.ds.rail5_top_left, geometry.ds.rail5_top_right, geometry.ds.rail5_base_right, geometry.ds.rail5_base_left];
    };
    module old.DescriptorReview.library.ds ds {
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

      place "@view/%5B%22rib_frame_ds_reuse_5%22%2Cfalse%2C%22rib_frame_ds_reuse_5%22%5D" x 772.6286675221479 y 143.07723422051077;
      place "@view/%5B%22rib_frame_ds_reuse_5%22%2Cfalse%2C%22rib_frame_rib4%22%5D" x 429.0387856463654 y -377.56492363745895;

      place "@view/%5B%22rib_frame_ds_reuse_5%22%2Cfalse%2C%22rib_frame_rib5%22%5D" x 332.19182704591634 y 832.5341144915639;

      place "@view/%5B%22%22%2Cfalse%2C%22rib_frame_rib0%22%5D" x 287 y -424.37499999999955;
    }
  }
}


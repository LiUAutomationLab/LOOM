MT RibFrameRectangles {
  descriptor { version "0.4"; usage Instance; source "ManualDemo"; }
  naturalLanguage { summary "Seven reusable rectangular ribs connected by four longitudinal rails."; concepts { Geometry.StructuralFrame; } }
  configuration {
    parameter Length length domain [1 mm, 1000000 mm] default 6000 mm;
    parameter Length width domain [1 mm, 1000000 mm] default 4000 mm;
    parameter Length height domain [1 mm, 1000000 mm] default 3000 mm;
    parameter Ratio centreY domain [0, 1] default 0.5;
    parameter Ratio centreZ domain [0, 1] default 0.5;
  }
  engineering {
    product structure { label "Rib Frame"; }
    component rib_frame { parent structure; quantity 1; label "Rib frame"; geometry frameAssembly; }
  }
  geometryObjects {
    frame CoordinateFrame world { translation [0 mm, 0 mm, 0 mm]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    frame CoordinateFrame rib0Frame { parent world; translation [0 mm, 0 mm, 0 mm]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    object Profile rib0 { owner rib_frame; label "Rib 1"; frame rib0Frame; origin Derived; state Resolved; }
    frame CoordinateFrame rib1Frame { parent world; translation [configuration.length * 1 / 6, 0 mm, 0 mm]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    object Profile rib1 { owner rib_frame; label "Rib 2"; frame rib1Frame; origin Derived; state Resolved; }
    frame CoordinateFrame rib2Frame { parent world; translation [configuration.length * 2 / 6, 0 mm, 0 mm]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    object Profile rib2 { owner rib_frame; label "Rib 3"; frame rib2Frame; origin Derived; state Resolved; }
    frame CoordinateFrame rib3Frame { parent world; translation [configuration.length * 3 / 6, 0 mm, 0 mm]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    object Profile rib3 { owner rib_frame; label "Rib 4"; frame rib3Frame; origin Derived; state Resolved; }
    frame CoordinateFrame rib4Frame { parent world; translation [configuration.length * 4 / 6, 0 mm, 0 mm]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    object Profile rib4 { owner rib_frame; label "Rib 5"; frame rib4Frame; origin Derived; state Resolved; }
    frame CoordinateFrame rib5Frame { parent world; translation [configuration.length * 5 / 6, 0 mm, 0 mm]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    object Profile rib5 { owner rib_frame; label "Rib 6"; frame rib5Frame; origin Derived; state Resolved; }
    frame CoordinateFrame rib6Frame { parent world; translation [configuration.length * 6 / 6, 0 mm, 0 mm]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    object Profile rib6 { owner rib_frame; label "Rib 7"; frame rib6Frame; origin Derived; state Resolved; }
    object Line rail0_baseLeft { owner rib_frame; origin Derived; state Resolved; }
    object Line rail0_baseRight { owner rib_frame; origin Derived; state Resolved; }
    object Line rail0_topRight { owner rib_frame; origin Derived; state Resolved; }
    object Line rail0_topLeft { owner rib_frame; origin Derived; state Resolved; }
    object Line rail1_baseLeft { owner rib_frame; origin Derived; state Resolved; }
    object Line rail1_baseRight { owner rib_frame; origin Derived; state Resolved; }
    object Line rail1_topRight { owner rib_frame; origin Derived; state Resolved; }
    object Line rail1_topLeft { owner rib_frame; origin Derived; state Resolved; }
    object Line rail2_baseLeft { owner rib_frame; origin Derived; state Resolved; }
    object Line rail2_baseRight { owner rib_frame; origin Derived; state Resolved; }
    object Line rail2_topRight { owner rib_frame; origin Derived; state Resolved; }
    object Line rail2_topLeft { owner rib_frame; origin Derived; state Resolved; }
    object Line rail3_baseLeft { owner rib_frame; origin Derived; state Resolved; }
    object Line rail3_baseRight { owner rib_frame; origin Derived; state Resolved; }
    object Line rail3_topRight { owner rib_frame; origin Derived; state Resolved; }
    object Line rail3_topLeft { owner rib_frame; origin Derived; state Resolved; }
    object Line rail4_baseLeft { owner rib_frame; origin Derived; state Resolved; }
    object Line rail4_baseRight { owner rib_frame; origin Derived; state Resolved; }
    object Line rail4_topRight { owner rib_frame; origin Derived; state Resolved; }
    object Line rail4_topLeft { owner rib_frame; origin Derived; state Resolved; }
    object Line rail5_baseLeft { owner rib_frame; origin Derived; state Resolved; }
    object Line rail5_baseRight { owner rib_frame; origin Derived; state Resolved; }
    object Line rail5_topRight { owner rib_frame; origin Derived; state Resolved; }
    object Line rail5_topLeft { owner rib_frame; origin Derived; state Resolved; }
    object GeometricAssembly frameAssembly { owner rib_frame; origin Derived; state Resolved; members [rib0, rib1, rib2, rib3, rib4, rib5, rib6, rail0_baseLeft, rail0_baseRight, rail0_topRight, rail0_topLeft, rail1_baseLeft, rail1_baseRight, rail1_topRight, rail1_topLeft, rail2_baseLeft, rail2_baseRight, rail2_topRight, rail2_topLeft, rail3_baseLeft, rail3_baseRight, rail3_topRight, rail3_topLeft, rail4_baseLeft, rail4_baseRight, rail4_topRight, rail4_topLeft, rail5_baseLeft, rail5_baseRight, rail5_topRight, rail5_topLeft]; }
  }
  geometryMethods {
    geometryObjects.rib0 = module Geometry.Profiles.RectangleProfile2 {
      plane = "YZ"; lx = 0 mm; ly = configuration.width; lz = configuration.height;
      cx = 0; cy = configuration.centreY; cz = configuration.centreZ;
    };
    geometryObjects.rib1 = module Geometry.Profiles.RectangleProfile2 {
      plane = "YZ"; lx = 0 mm; ly = configuration.width; lz = configuration.height;
      cx = 0; cy = configuration.centreY; cz = configuration.centreZ;
    };
    geometryObjects.rib2 = module Geometry.Profiles.RectangleProfile2 {
      plane = "YZ"; lx = 0 mm; ly = configuration.width; lz = configuration.height;
      cx = 0; cy = configuration.centreY; cz = configuration.centreZ;
    };
    geometryObjects.rib3 = module Geometry.Profiles.RectangleProfile2 {
      plane = "YZ"; lx = 0 mm; ly = configuration.width; lz = configuration.height;
      cx = 0; cy = configuration.centreY; cz = configuration.centreZ;
    };
    geometryObjects.rib4 = module Geometry.Profiles.RectangleProfile2 {
      plane = "YZ"; lx = 0 mm; ly = configuration.width; lz = configuration.height;
      cx = 0; cy = configuration.centreY; cz = configuration.centreZ;
    };
    geometryObjects.rib5 = module Geometry.Profiles.RectangleProfile2 {
      plane = "YZ"; lx = 0 mm; ly = configuration.width; lz = configuration.height;
      cx = 0; cy = configuration.centreY; cz = configuration.centreZ;
    };
    geometryObjects.rib6 = module Geometry.Profiles.RectangleProfile2 {
      plane = "YZ"; lx = 0 mm; ly = configuration.width; lz = configuration.height;
      cx = 0; cy = configuration.centreY; cz = configuration.centreZ;
    };
    geometryObjects.rail0_baseLeft = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.rib0.baseLeft;
      endPoint = geometryObjects.rib1.baseLeft;
    };
    geometryObjects.rail0_baseRight = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.rib0.baseRight;
      endPoint = geometryObjects.rib1.baseRight;
    };
    geometryObjects.rail0_topRight = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.rib0.topRight;
      endPoint = geometryObjects.rib1.topRight;
    };
    geometryObjects.rail0_topLeft = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.rib0.topLeft;
      endPoint = geometryObjects.rib1.topLeft;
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
  }
}


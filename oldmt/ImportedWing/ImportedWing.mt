MT ImportedWing {
  descriptor { version "0.4"; usage Instance; source "CPACS"; sourceFile "basicWing.xml"; }
  naturalLanguage { summary "CPACS aircraft skeleton: 1 wing(s), 0 fuselage(s), points and lines only."; }
  configuration {
    parameter Length w1OffsetX default 0 m;
    parameter Length w1OffsetY default 0 m;
    parameter Length w1OffsetZ default 0 m;
    parameter Length w1Section1X default 0 m;
    parameter Length w1Section1Y default 0 m;
    parameter Length w1Section1Z default 0 m;
    parameter Length w1Chord1 default 1 m;
    parameter Length w1Section2X default 0.5 m;
    parameter Length w1Section2Y default 1 m;
    parameter Length w1Section2Z default 0 m;
    parameter Length w1Chord2 default 0.5 m;
  }
  geometry {
    frame CoordinateFrame world { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Geometry.Points.PointXYZ w1Leading1 { label "main wing section 1 leading"; x = configuration.w1OffsetX + 1 * (configuration.w1Section1X + 0 m); y = configuration.w1OffsetY + 1 * (configuration.w1Section1Y + 0 m); z = configuration.w1OffsetZ + 1 * (configuration.w1Section1Z + 0 m); };
    module Geometry.Points.PointOffset w1Trailing1 { label "main wing section 1 trailing"; referencePoint = geometry.w1Leading1; dx = configuration.w1Chord1; dy = 0 m; dz = 0 m; };
    module Geometry.Curves.TwoPointLine w1Chord1Line { startPoint = geometry.w1Leading1; endPoint = geometry.w1Trailing1; };
    module Geometry.Points.PointXYZ w1Leading2 { label "main wing section 2 leading"; x = configuration.w1OffsetX + 1 * (configuration.w1Section2X + 0 m); y = configuration.w1OffsetY + 1 * (configuration.w1Section2Y + 0 m); z = configuration.w1OffsetZ + 1 * (configuration.w1Section2Z + 0 m); };
    module Geometry.Points.PointOffset w1Trailing2 { label "main wing section 2 trailing"; referencePoint = geometry.w1Leading2; dx = configuration.w1Chord2; dy = 0 m; dz = 0 m; };
    module Geometry.Curves.TwoPointLine w1Chord2Line { startPoint = geometry.w1Leading2; endPoint = geometry.w1Trailing2; };
    module Geometry.Curves.TwoPointLine w1LeadingEdge1 { startPoint = geometry.w1Leading1; endPoint = geometry.w1Leading2; };
    module Geometry.Curves.TwoPointLine w1TrailingEdge1 { startPoint = geometry.w1Trailing1; endPoint = geometry.w1Trailing2; };
  }
}

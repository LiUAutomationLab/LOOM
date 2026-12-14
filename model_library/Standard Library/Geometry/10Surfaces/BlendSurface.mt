MT BlendSurface {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A bridge across the gap between two surfaces: it starts at the edge of surfaceA nearest nearA and ends at the edge of surfaceB nearest nearB, tangent (G1) or curvature continuous (G2) to both, closed at the sides by straight lines between the edge ends. continuity G0 only meets the edges; continuityB gives the end at surfaceB its own continuity (same: as continuity). bulge sets how far the blend leaves each edge along its surface before turning to the other, as a share of the gap (1: as before; more swells the blend, less flattens it; G0 and G1 ends). G3 matches the third derivative across the edge. Alignment pairs edge directions; seam rotates the starting correspondence on closed edges. stitch sews the blend to both surfaces, giving one surface."; useWhen "Use it to bridge a gap between two separate surfaces with a smooth, tangent transition."; }
  methodSignature {
    values configuration;
    output Surface surface;
  }
  configuration {
    parameter Surface surfaceA required;
    parameter Surface surfaceB required;
    parameter Point nearA required;
    parameter Point nearB required;
    parameter String continuity domain ["G0", "G1", "G2", "G3"] default "G1";
    parameter String continuityB domain ["same", "G0", "G1", "G2", "G3"] default "same";
    parameter String alignment domain ["auto", "same", "reverse"] default "auto";
    parameter Angle seam domain [-360 deg,360 deg] default 0 deg;
    parameter Real bulge domain [0.05,10] default 1;
    parameter Boolean stitch default false;
  }
  algorithm {
    operation blendSurface;
  }
}

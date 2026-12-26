MT NetSurface {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "One smooth skin through a net of curves: every curve along crosses every curve across, and the skin runs through all of them. Each outer edge is sharp (C0), tangent (G1), or with the same curvature (G2) or change of curvature (G3) as the surface it meets. Closed curves make a skin that goes all round, like rings and ribs. deviation is how far the skin lies from the curves."; useWhen "Use it when the shape is drawn as lines both ways: a palm rest, a bonnet, a bottle with ribs. For sections in one direction use a loft; for an opening with edges only use BoundarySurface."; }
  outputs {
    output Surface surface;
    output Length deviation;
  }
  parameters {
    parameter List<Curve> along required;
    parameter List<Curve> across required;
    parameter List<Surface> adjacent default [];
    parameter String continuity domain ["C0", "G1", "G2", "G3"] default "G1";
    parameter List<String> continuities default [];
  }
  steps {
    operation netSurface;
  }
}

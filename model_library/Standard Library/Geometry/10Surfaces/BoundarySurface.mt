MT BoundarySurface {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A surface across boundary curves that meet end to end. method filling takes any number of curves; a curve that runs along an edge of one of the adjacent surfaces is met tangent (G1) or curvature continuous (G2) to it, the others only touch (C0); through pulls the surface through extra points. method coons builds a Coons patch across two to four curves. continuities gives each boundary curve its own continuity (C0, G1 through G4, in the order of curves) where it meets a neighbouring surface. crown raises the middle of the patch along its normal by that height (negative: the other way; filling method only). join sews the finished patch to the surfaces it touches, giving one surface."; useWhen "Use it to create a surface across boundary curves that meet end to end."; }
  methodSignature {
    values configuration;
    output Surface surface;
  }
  configuration {
    parameter List<Curve> curves required;
    parameter List<Surface> adjacent default [];
    parameter String method domain ["filling", "coons"] default "filling";
    parameter String continuity domain ["C0", "G1", "G2", "G3", "G4"] default "G1";
    parameter List<Point> through default [];
    parameter List<String> continuities default [];
    parameter Length crown domain [-1 m,1 m] default 0 m;
    parameter List<Surface> join default [];
  }
  algorithm {
    operation boundarySurface;
  }
}

MT HoseAssembly {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A flexible hose on a route with an end fitting at each end. hoseType and size set the diameters, the least bend radius and the pressure (EN 853, one or two steel braids); a tighter bend is warned about, as in Pipe run. The hose is cut to the next round length of roundTo, never shorter than its way plus slack; it is drawn along the route, and the spare length is told, not drawn. endA and endB name the fittings (for example DKOL M22), none leaves one out. The fittings are a stand-in shape: choose the real ones from your hose maker."; useWhen "Use it for a hose between two ports."; }
  outputs {
    output List<Solid> parts;
    output Length cutLength;
    output Length way;
    output Length radius;
  }
  parameters {
    parameter Curve route required;
    parameter String hoseType domain specNames("hose_sizes") default "EN 853 2SN";
    parameter String size default "DN12";
    parameter String endA default "";
    parameter String endB default "";
    parameter Length roundTo domain [0 m,10 m] default 0.01 m;
    parameter Length slack domain [0 m,100 m] default 0 m;
    parameter Length radius domain [0 m,10 m] default 0 m;
    parameter String material default "Rubber";
    parameter String line default "";
  }
  steps {
    operation hoseAssembly;
  }
}

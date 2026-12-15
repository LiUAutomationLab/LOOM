MT CableTray {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "An open tray or a closed duct along a route, with how full it is. The route is the middle of the inside floor. cables are the cable runs and harnesses in it; cableTypes adds cables that are not drawn, as type|how many. fill is the area of the cables against the inside of the tray. maxFill warns when it is over; 0 sets no limit, as the limit depends on the rules you work to. up is the way the open side looks."; useWhen "Use it to hold cables along a wall or under a ceiling and to check that they fit."; }
  outputs {
    output Solid solid;
    output Real fill;
  }
  parameters {
    parameter Curve route required;
    parameter String kind domain ["tray", "duct"] default "tray";
    parameter Length width domain [1 mm,5 m] default 100 mm;
    parameter Length height domain [1 mm,2 m] default 50 mm;
    parameter Length wall domain [0.1 mm,0.05 m] default 1.5 mm;
    parameter List<Solid> cables default [];
    parameter List<String> cableTypes default [];
    parameter Real maxFill domain [0,1] default 0;
    parameter Real upX default 0;
    parameter Real upY default 0;
    parameter Real upZ default 1;
    parameter String material default "Steel";
  }
  steps {
    operation cableTray;
  }
}

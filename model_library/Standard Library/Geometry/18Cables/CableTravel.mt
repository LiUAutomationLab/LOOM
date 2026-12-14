MT CableTravel {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A cable that crosses a moving joint: how much length it needs over the joint motion, with slack, between two routes."; useWhen "Use it to size a cable crossing a moving joint, calculating the length needed over the motion with slack."; }
  methodSignature {
    values configuration;
    output Solid solid;
    output Length needed;
    output Length lengthA;
    output Length lengthB;
    output Length takeUp;
  }
  configuration {
    parameter Route routeA required;
    parameter Route routeB required;
    parameter String cableType domain specNames("cable_types") default "signal 4x0.25";
    parameter String motion domain ["static", "dynamic"] default "dynamic";
    parameter Length outsideDiameter domain [0 m,0.2 m] default 0 m;
    parameter Length slack domain [0 m,10 m] default 0 m;
    parameter String label default "";
    parameter String color default "";
    parameter String material default "Rubber";
    parameter String colour default "";
  }
  algorithm {
    operation cableTravel;
  }
}

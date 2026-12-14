MT PortAt {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A connection point on a part: where a pipe or cable joins it. at is a point that carries a direction (a Directed point, such as the point picked on a face: the direction is the way a pipe or cable leaves the part). name is how the port is found again (outlet, inlet, brake). size is the outside diameter or bore it takes, kind is pipe, tube, hose, flange, thread, cable or connector, standard names the flange class, thread or connector family, and stubLength is the straight a run keeps before it may bend. The port is a record on the part: it moves with it, through booleans and through joint poses, and every run computed from it follows. Give a part several ports by chaining PortAt."; useWhen "Use it to define a connection point on a solid part where a pipe or cable joins."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Point at required;
    parameter String name default "port";
    parameter Length size domain [0 m,5 m] default 0 m;
    parameter String kind domain ["pipe", "tube", "hose", "flange", "thread", "cable", "connector"] default "pipe";
    parameter String standard default "";
    parameter Length stubLength domain [0 m,5 m] default 0 m;
  }
  algorithm {
    operation portAt;
  }
}

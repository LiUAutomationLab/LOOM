MT Port {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A connection point as a value: at is a point that carries a direction (a Directed point), the way a pipe or cable leaves; size is its outside diameter or bore, kind and standard say what joins there. Feed it to Pipe route, Spline cable or Port on part, anywhere a Port or a Point is wanted."; useWhen "Use it to define a new connection point with a specific location, direction, and size for a pipe or cable."; }
  methodSignature {
    values configuration;
    output Port port;
  }
  configuration {
    parameter Point at required;
    parameter String name default "port";
    parameter Length size domain [0 m,5 m] default 0 m;
    parameter String kind domain ["pipe", "tube", "hose", "flange", "thread", "cable", "connector"] default "pipe";
    parameter String standard default "";
    parameter Length stubLength domain [0 m,5 m] default 0 m;
  }
  algorithm {
    operation portValue;
  }
}

MT PortIn {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Read a named port of a part as it is posed now: port is where it is, with the direction a run leaves in, size is its outside diameter or bore, and stub is the straight a run keeps before it may bend. Feed the port to Pipe route (startPort or endPort). The part must be the solid that carries the port (the output of Port, or of a move or joint that posed it), so a port always follows its part."; useWhen "Read the position, direction, size, and stub of a named port on a solid to start a pipe run."; }
  methodSignature {
    values configuration;
    output Port port;
    output Length size;
    output Length stub;
  }
  configuration {
    parameter Solid solid required;
    parameter String name required;
  }
  algorithm {
    operation portIn;
  }
}

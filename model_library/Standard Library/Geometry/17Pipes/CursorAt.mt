MT CursorAt {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A cursor on a port, to write a route as steps: it starts at the port facing the way a run leaves it. Then Cursor go moves it forward, Cursor turn turns it left, right, up or down, and Cursor route makes the Route to an end port."; useWhen "Start a pipe route at a specific port, setting the initial position and direction before adding segments."; }
  methodSignature {
    value Port port source configuration.port;
    output Cursor cursor;
  }
  configuration {
    parameter Port port required;
  }
  algorithm {
    operation cursorAt;
  }
}

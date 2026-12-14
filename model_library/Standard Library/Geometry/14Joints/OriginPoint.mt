MT OriginPoint {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Origin point: reads the joint origin called name back from a part where its joints have put it now, as a point that carries the origin axis. Expose it as a model output to follow it with Motion trace or to drive it to a target with Reach point (a tool tip, a pedal, a gripper centre)."; useWhen "Use it to read the current position of a named joint origin from a part, returning a point with its axis."; }
  methodSignature {
    values configuration;
    output Point point;
  }
  configuration {
    parameter Solid solid required;
    parameter String name default "origin";
  }
  algorithm {
    operation originPoint;
  }
}

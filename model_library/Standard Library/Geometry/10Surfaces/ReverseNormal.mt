MT ReverseNormal {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "The same surface facing the other way: its normal is reversed, so a later thicken or offset goes to the other side. With points at, only the faces nearest them are turned round."; useWhen "Use it when a later thicken or offset must go to the opposite side of the surface."; }
  methodSignature {
    values configuration;
    output Surface surface;
  }
  configuration {
    parameter Surface surface required;
    parameter List<Point> at default [];
  }
  algorithm {
    operation reverseNormal;
  }
}

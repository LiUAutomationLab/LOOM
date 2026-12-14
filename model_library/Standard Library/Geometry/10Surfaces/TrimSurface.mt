MT TrimSurface {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Cuts a surface where the tool crosses it and keeps the side with the point keep (the piece nearest it and every piece joined to it by an edge the tool did not make). The tool is a surface, or a plane (leave tool unset: a square of the plane bigger than the surface), or curves such as a sketch's (pushed both ways along the plane's normal, else along the surface's normal at keep, so they trim as if projected). extendTool grows the tool's edges first when it falls short. more keeps the pieces near further points as well. mutual also trims the tool by the surface, keeping its piece at toolKeep (its biggest piece when unset), and sews the two kept sides into one shell."; useWhen "Use it to cut a surface with a tool, keeping the piece nearest the point you specify."; }
  methodSignature {
    value Surface surface source configuration.surface;
    value Surface tool source configuration.tool optional;
    value Point keep source configuration.keep;
    value Plane plane source configuration.plane optional;
    value List<Curve> curves source configuration.curves;
    value Length extendTool source configuration.extendTool;
    value List<Point> more source configuration.more;
    value Boolean mutual source configuration.mutual;
    value Point toolKeep source configuration.toolKeep optional;
    output Surface surface;
  }
  configuration {
    parameter Surface surface required;
    parameter Surface tool optional;
    parameter Point keep required;
    parameter Plane plane optional;
    parameter List<Curve> curves default [];
    parameter Length extendTool domain [0 m,10 m] default 0 m;
    parameter List<Point> more default [];
    parameter Boolean mutual default false;
    parameter Point toolKeep optional;
  }
  algorithm {
    operation trimSurface;
  }
}

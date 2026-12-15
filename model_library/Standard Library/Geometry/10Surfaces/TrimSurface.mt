MT TrimSurface {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  about { summary "Cuts a surface where the tool crosses it and keeps the side with the point keep (the piece nearest it and every piece joined to it by an edge the tool did not make). The tool is a surface, or a plane (leave tool unset: a square of the plane bigger than the surface), or curves such as a sketch's (pushed both ways along the plane's normal, else along the surface's normal at keep, so they trim as if projected). extendTool grows the tool's edges first when it falls short. more keeps the pieces near further points as well. mutual also trims the tool by the surface, keeping its piece at toolKeep (its biggest piece when unset), and sews the two kept sides into one shell."; useWhen "Use it to cut a surface with a tool, keeping the piece nearest the point you specify."; }
  outputs {
    value Surface surface source parameters.surface;
    value Surface tool source parameters.tool optional;
    value Point keep source parameters.keep;
    value Plane plane source parameters.plane optional;
    value List<Curve> curves source parameters.curves;
    value Length extendTool source parameters.extendTool;
    value List<Point> more source parameters.more;
    value Boolean mutual source parameters.mutual;
    value Point toolKeep source parameters.toolKeep optional;
    output Surface surface;
  }
  parameters {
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
  steps {
    operation trimSurface;
  }
}

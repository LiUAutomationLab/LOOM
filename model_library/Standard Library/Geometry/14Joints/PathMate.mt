MT PathMate {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Path mate: moves a part so its point fromPoint lies on a path, the curves of path joined end to end in order (an edge chain, a sketch's curves), at position (0 is the start of the path, 1 its end, measured by length). With align the part's axis fromNx, fromNy, fromNz (in its own coordinates) is turned along the path at that place, flip turns it the other way; without it the part only slides. Drive position to run the part along a curved slot, a track or a cable route. pathAt (clicks on edges of pathSolid) takes the path straight from the edges of a body instead of curves: the edges clicked, joined end to end, and with tangentChain (on by default) every edge that runs on smoothly from them, so one click on a slot rim takes the whole rim; the path starts at the end nearer the first click; path is then left unset."; useWhen "Use it to run a pin, a slider or a carriage along a curved path, where a slider joint only follows a straight line."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Point fromPoint required;
    parameter Real fromNx default 0; parameter Real fromNy default 0; parameter Real fromNz default 1;
    parameter List<Curve> path optional;
    parameter Solid pathSolid optional;
    parameter List<Point> pathAt default [];
    parameter Boolean tangentChain default true;
    parameter Real position domain [0, 1] default 0;
    parameter Boolean align default false;
    parameter Boolean flip default false;
  }
  algorithm {
    operation pathMate;
  }
}

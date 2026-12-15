MT PipeSlope {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A route whose level legs fall so many millimetres per metre along the way, for drains and condensate. Legs that run straight up or down stay upright; a leg that already falls more stays as it is. hold start keeps the first point and lets the end go down by drop; both ends keeps the end too and takes the fall out of the last upright leg, or says that there is none. Use the route output for the pieces. The route check then checks the fall of every leg."; useWhen "Use it to give a drain line a steady fall."; }
  outputs {
    output Route route;
    output Length length;
    output Integer bendCount;
    output Length drop;
  }
  parameters {
    parameter Curve route required;
    parameter Real fall domain [0,200] default 10;
    parameter String hold domain ["start", "both ends"] default "start";
  }
  steps {
    operation pipeSlope;
  }
}

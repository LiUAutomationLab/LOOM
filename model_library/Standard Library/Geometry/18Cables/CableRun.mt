MT CableRun {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A cable laid on a route (from Pipe route, or any polyline). cableType is a type from the cable pack (Standard Library/Specs/cable_types.json): it sets the outside diameter, the colour, the mass per metre and the minimum bend radius as a multiple of the diameter, with a static value for a fixed cable and a dynamic value for one that moves with a joint: motion chooses. radius (0 means the type's minimum) is the bend radius used, outsideDiameter (0 means the type's) overrides the diameter, slack is extra length for strain relief and movement, label is the wire's signal name and color overrides the colour. The cable is a solid round section; its record carries the rule so the route check reports a bend tighter than the minimum and an end that is near a port but not on it, and the wire list reads its length with slack. Published bend-radius guidance (about 4 to 8 x D unshielded, 12 x D shielded, about 10 x D when moving) is a default to confirm per datasheet."; useWhen "Use it to create a solid cable along a fixed route, such as a pipe or polyline, for a static installation."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Curve route required;
    parameter String cableType domain specNames("cable_types") default "signal 4x0.25";
    parameter String motion domain ["static", "dynamic"] default "static";
    parameter Length outsideDiameter domain [0 m,0.2 m] default 0 m;
    parameter Length radius domain [0 m,5 m] default 0 m;
    parameter Length slack domain [0 m,10 m] default 0 m;
    parameter String label default "";
    parameter String color default "";
    parameter String material default "Rubber";
    parameter String colour default "";
  }
  algorithm {
    operation cableRun;
  }
}

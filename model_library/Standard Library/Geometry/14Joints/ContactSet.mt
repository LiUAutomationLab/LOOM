MT ContactSet {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Contact set: parts that may not pass through each other while joints move: solid and every part of solids. With enabled true, every build checks them: two that overlap make an error naming them, so Drive joints, a sweep and a motion study stop where they meet, as they stop at a joint limits. clearance also counts parts closer than that as touching. enabled false keeps the set but checks nothing. solids is all the parts of the set, clicked or picked in the Browser (Ctrl+A picks every part). solid is optional (files before 2026-12-09 give their first part there): it joins the set when given. solid comes out unchanged, the first of solids when solid is not given (use it downstream so the set is always built); gap is the smallest distance between the parts, contacts how many pairs touch."; useWhen "Add it to an assembly to stop parts from passing through each other while joints move."; }
  methodSignature {
    values configuration;
    output Solid solid;
    output Length gap;
    output Integer contacts;
  }
  configuration {
    parameter Solid solid optional;
    parameter List<Solid> solids required;
    parameter String name default "Contact set";
    parameter Boolean enabled default true;
    parameter Length clearance default 0 m;
  }
  algorithm {
    operation contactSet;
  }
}

MT ContactSet {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Contact set: parts that may not pass through each other while joints move: every part of solids. With enabled true, every build checks them: two that overlap make an error naming them, so Drive joints, a sweep and a motion study stop where they meet, as they stop at a joint limits. clearance also counts parts closer than that as touching. enabled false keeps the set but checks nothing. solids is all the parts of the set, clicked or picked in the Browser (Ctrl+A picks every part). solid comes out unchanged: the first of solids (use it downstream so the set is always built); gap is the smallest distance between the parts, contacts how many pairs touch."; useWhen "Add it to an assembly to stop parts from passing through each other while joints move."; }
  outputs {
    output Solid solid;
    output Length gap;
    output Integer contacts;
  }
  parameters {
    parameter List<Solid> solids required;
    parameter String name default "Contact set";
    parameter Boolean enabled default true;
    parameter Length clearance default 0 m;
  }
  steps {
    operation contactSet;
  }
}

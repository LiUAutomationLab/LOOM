MT PlasticDefaults {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "The plastic rule's numbers for a plastic feature (Boss uses it): with use true, draft is at least the rule's least draft and ribThickness is the rule's rib ratio times the wall (wall 0: the middle of the rule's wall range); with use false the values given pass through. The rule is the one the part names (Assign plastic rule), or default. solid passes through."; }
  methodSignature {
    values configuration;
    output Solid solid;
    output Angle draft;
    output Length ribThickness;
    output Length wall;
    output Length nominalRadius;
    output Length clearance;
    output Length knifeEdge;
    output Length revealHeight;
  }
  configuration {
    parameter Solid solid required;
    parameter Boolean use default false;
    parameter Angle draft domain [0 deg,45 deg] default 0 deg;
    parameter Length ribThickness domain [0.000001 m,1 m] default 1 mm;
    parameter Length wall domain [0 m,1 m] default 0 m;
  }
  algorithm {
    operation plasticDefaults;
  }
}

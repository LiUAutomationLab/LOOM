MT AssignPlasticRule {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Names the plastic rule a moulded part is judged by: its wall band, least draft, pull direction and sink and rib ratios, from the plastic_rules spec pack (Plastic > Rules > Plastic rules adds or edits rules). Mould check then checks this part by that rule; parts without one take the default rule. The solid is unchanged."; useWhen "Assign a specific plastic rule to a solid to define its wall band, draft, and sink ratios."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter String rule domain specNames("plastic_rules") default "default";
  }
  algorithm {
    operation assignPlasticRule;
  }
}

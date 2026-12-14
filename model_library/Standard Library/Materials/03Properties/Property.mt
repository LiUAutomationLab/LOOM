MT Property {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "One material property with its value, unit, temperature and source.";
    concepts {
      Materials.Property;
    }
  }

  configuration {
    parameter String name default "yield strength";
    parameter Real value default 355;
    parameter String unit default "MPa";
    parameter Real temperature default 20;
    parameter String source default "";
  }

}

MT Property {
  descriptor { role Declaration; }
  about {
    summary "One material property with its value, unit, temperature and source.";
    concepts {
      Materials.Property;
    }
  }

  parameters {
    parameter String name default "yield strength";
    parameter Real value default 355;
    parameter String unit default "MPa";
    parameter Real temperature default 20;
    parameter String source default "";
  }

}

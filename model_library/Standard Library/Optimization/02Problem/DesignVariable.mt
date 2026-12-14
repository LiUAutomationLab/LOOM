MT DesignVariable {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "A parameter the study may change, with its kind and range.";
    concepts {
      Optimization.DesignVariable;
    }
  }

  configuration {
    parameter String parameter default "";
    parameter String kind domain ["real", "int"] default "real";
    parameter Real lower default 0;
    parameter Real upper default 1;
    parameter Real baseline default 0;
  }

}

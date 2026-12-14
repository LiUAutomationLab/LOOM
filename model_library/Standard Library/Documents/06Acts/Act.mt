MT Act {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L3"; family "13"; }
  naturalLanguage {
    summary "Something a person with authority did to a document or its statements: who decided (authority), and three dates written year-month-day: signed (when it was decided), effective (when it takes effect) and recorded (when it was entered). A document writes them as words after a decision.";
    concepts {
      Documents.Act;
      SPS.Core.Act;
    }
  }

  configuration {
    parameter String authority default "";
    parameter String signed default "";
    parameter String effective default "";
    parameter String recorded default "";
  }

  engineering {
    module Documents.Interfaces.CitableUnit unit;
    expose interface unit.contract as citable cardinality [1, 1];
  }

}

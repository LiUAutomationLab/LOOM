MT Function {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "What a system must do, apart from what does it.";
    concepts {
      Systems.Function;
    }
  }

  configuration {
    parameter String verb default "";
    parameter String object default "";
  }

  engineering {
    module Systems.Interfaces.AspectInterface aspect;
    expose interface aspect.contract as aspectPort cardinality [1, 1];
  }

}

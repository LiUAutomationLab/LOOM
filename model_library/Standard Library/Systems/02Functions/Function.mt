MT Function {
  descriptor { role Declaration; }
  about {
    summary "What a system must do, apart from what does it.";
    concepts {
      Systems.Function;
    }
  }

  parameters {
    parameter String verb default "";
    parameter String object default "";
  }

  engineering {
    module Systems.Interfaces.AspectInterface aspect;
    expose interface aspect.contract as aspectPort cardinality [1, 1];
  }

}

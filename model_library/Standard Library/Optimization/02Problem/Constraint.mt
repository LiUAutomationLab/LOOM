MT Constraint {
  descriptor { role Declaration; }
  about {
    summary "A limit a design must keep for its run to count as feasible.";
    concepts {
      Optimization.Constraint;
    }
  }

  parameters {
    parameter String quantity default "";
    parameter String comparison domain ["<=", ">="] default "<=";
    parameter Real limit default 0;
  }

}

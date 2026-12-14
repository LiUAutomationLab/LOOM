MT Constraint {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "A limit a design must keep for its run to count as feasible.";
    concepts {
      Optimization.Constraint;
    }
  }

  configuration {
    parameter String quantity default "";
    parameter String comparison domain ["<=", ">="] default "<=";
    parameter Real limit default 0;
  }

}

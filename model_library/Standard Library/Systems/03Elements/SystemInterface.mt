MT SystemInterface {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "Where two system elements meet and what passes between them.";
    concepts {
      Systems.Interface;
    }
  }

  configuration {
    parameter String passes domain ["force", "energy", "material", "signal", "information"] default "signal";
  }

  engineering {
    module Systems.Interfaces.AspectInterface sides;
    require interface sides.contract as sidePort cardinality [2, 2];
  }

}

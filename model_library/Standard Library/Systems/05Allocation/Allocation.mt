MT Allocation {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "Assigns a function to the system element that does it.";
    concepts {
      Systems.Allocation;
    }
  }

  configuration {
    parameter String function default "";
    parameter String element default "";
  }

}

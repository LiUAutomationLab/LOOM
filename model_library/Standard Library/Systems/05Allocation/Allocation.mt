MT Allocation {
  descriptor { role Declaration; }
  about {
    summary "Assigns a function to the system element that does it.";
    concepts {
      Systems.Allocation;
    }
  }

  parameters {
    parameter String function default "";
    parameter String element default "";
  }

}

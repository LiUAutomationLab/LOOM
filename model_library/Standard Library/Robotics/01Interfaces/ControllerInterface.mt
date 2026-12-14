MT ControllerInterface {
  descriptor { role Interface; }
  naturalLanguage {
    summary "Carries what a robot controller gives and takes: joint values, commands and its state.";
    concepts {
      Interfaces.RoboticsInterface;
    }
  }

  contract {
    interface ControllerInterface contract {
      field String jointValues optional;
      field String state optional;
    }
  }

}

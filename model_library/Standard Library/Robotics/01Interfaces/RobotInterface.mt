MT RobotInterface {
  descriptor { role Interface; }
  naturalLanguage {
    summary "Carries how a robot connects: its mounting flange and its tool flange.";
    concepts {
      Interfaces.RoboticsInterface;
    }
  }

  contract {
    interface RobotInterface contract {
      field ReferenceFrame mountingFlange optional;
      field ReferenceFrame toolFlange optional;
      field Real payload optional;
    }
  }

}

MT Station {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "A place in a line where steps are done, with its resources.";
    concepts {
      Production.Station;
    }
  }

  configuration {
    parameter Integer operators domain [0, 100] default 1;
  }

  engineering {
    module Production.Interfaces.MaterialFlowPort inflow;
    module Production.Interfaces.MaterialFlowPort outflow;
    module Robotics.Interfaces.RobotInterface robot;
    require interface inflow.contract as inPort cardinality [0, 8];
    expose interface outflow.contract as outPort cardinality [0, 8];
    require interface robot.contract as robotPort cardinality [0, 8];
  }

}

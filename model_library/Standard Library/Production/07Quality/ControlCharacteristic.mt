MT ControlCharacteristic {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "A characteristic production checks: how, how often, and what to do when it is out.";
    concepts {
      Production.ControlCharacteristic;
    }
  }

  configuration {
    parameter String characteristic default "";
    parameter String method default "";
    parameter String frequency default "";
    parameter String reactionPlan default "";
  }

}

MT BooleanDifferenceParts {
  descriptor { usage Template; implementation Primitive; }
  naturalLanguage { summary "Subtract the tool and return every remaining positive-volume native solid piece in spatial order. A complete cut returns an empty list. No disconnected piece is silently dropped."; }
  methodSignature {
    input Solid target source configuration.target;
    input Solid tool source configuration.tool;
    output List<Solid> solids;
  }
  configuration { parameter Solid target required; parameter Solid tool required; }
  algorithm { operation booleanDifferenceParts; arguments { target = inputs.target; tool = inputs.tool; } }
}

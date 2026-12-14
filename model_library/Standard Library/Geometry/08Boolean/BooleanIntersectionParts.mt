MT BooleanIntersectionParts {
  descriptor { usage Template; implementation Primitive; }
  naturalLanguage { summary "Return all positive-volume native solid pieces in the shared volume. Disjoint or merely touching operands return an empty list; disconnected pieces are retained in spatial order."; }
  methodSignature {
    input Solid target source configuration.target;
    input Solid tool source configuration.tool;
    output List<Solid> solids;
  }
  configuration { parameter Solid target required; parameter Solid tool required; }
  algorithm { operation booleanIntersectionParts; arguments { target = inputs.target; tool = inputs.tool; } }
}

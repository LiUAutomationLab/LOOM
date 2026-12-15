MT ProcessPlan {
  descriptor { role Declaration; }
  about {
    summary "The routing of a part: its steps in order, with resources and times.";
    concepts {
      Production.ProcessPlan;
    }
  }

  parameters {
    parameter String part default "";
    parameter String revision default "";
  }

  engineering {
    module Production.Interfaces.ProductInterface product;
    expose interface product.contract as productPort cardinality [1, 1];
  }

}

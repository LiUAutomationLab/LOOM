MT ResultQuantity {
  descriptor { role Interface; }
  about {
    summary "Carries one result quantity: its name, value, unit and where on the model it applies.";
    concepts {
      Interfaces.AnalysisInterface;
    }
  }

  contract {
    interface ResultQuantity contract {
      field String name optional;
      field Real value optional;
      field String unit optional;
      field String location optional;
    }
  }

}

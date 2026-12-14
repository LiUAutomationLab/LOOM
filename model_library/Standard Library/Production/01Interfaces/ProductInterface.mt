MT ProductInterface {
  descriptor { role Interface; }
  naturalLanguage {
    summary "Carries what a production step takes in and gives out: a part, its revision and a quantity.";
    concepts {
      Interfaces.ProductionInterface;
    }
  }

  contract {
    interface ProductInterface contract {
      field String part optional;
      field String revision optional;
      field Integer quantity optional;
    }
  }

}

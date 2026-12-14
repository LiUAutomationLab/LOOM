MT LegacyMap {
  descriptor {
    version "0.5"; usage Template;  implementation Primitive;
  }
  naturalLanguage { summary "Legacy compiler-specialized mapping retained for explicit migration. Apply a selected MT method to each ordered item. Item/Result are compiler type parameters; outputs specialize to named lists from the selected method."; }
  methodSignature {
    values configuration;
    output List<Result> results;
  }
  algorithm {
    operation collectionMap;
  }
  configuration {

    parameter List<Item> items required;
    parameter Type itemType required;
    parameter Method method required;
    parameter Bindings bindings required;
  }
}

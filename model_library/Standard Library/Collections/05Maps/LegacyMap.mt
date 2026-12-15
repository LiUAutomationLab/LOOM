MT LegacyMap {
  descriptor {
    version "0.5"; usage Template;  implementation Primitive;
  }
  about { summary "Legacy compiler-specialized mapping retained for explicit migration. Apply a selected MT method to each ordered item. Item/Result are compiler type parameters; outputs specialize to named lists from the selected method."; }
  outputs {
    output List<Result> results;
  }
  steps {
    operation collectionMap;
  }
  parameters {

    parameter List<Item> items required;
    parameter Type itemType required;
    parameter Method method required;
    parameter Bindings bindings required;
  }
}

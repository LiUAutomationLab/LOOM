MT LegacyMap {
  descriptor { deprecated true;
    version "0.5"; usage Template;  implementation Primitive;
  }
  naturalLanguage { summary "Legacy compiler-specialized mapping retained for explicit migration. Apply a selected MT method to each ordered item. Item/Result are compiler type parameters; outputs specialize to named lists from the selected method."; }
  methodSignature {
    input List<Item> items source configuration.items;
    input Type itemType source configuration.itemType;
    input Method method source configuration.method;
    input Bindings bindings source configuration.bindings;
    output List<Result> results;
  }
  algorithm {
    operation collectionMap;
    arguments {
      items = inputs.items;
      itemType = inputs.itemType;
      method = inputs.method;
      bindings = inputs.bindings;
    }
  }
  configuration {

    parameter List<Item> items required;
    parameter Type itemType required;
    parameter Method method required;
    parameter Bindings bindings required;
  }
}

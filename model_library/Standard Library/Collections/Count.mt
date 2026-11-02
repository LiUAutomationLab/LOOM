MT Count {
  descriptor {
    version "0.5"; usage Template;  implementation Primitive;
  }
  naturalLanguage { summary "Count an ordered collection; itemType closes the input contract at the call site."; }
  methodSignature { value List<Item> items source configuration.items; value Type itemType source configuration.itemType; output Integer count; }
  algorithm {
    operation collectionCount;
    arguments {
      items = inputs.items;
      itemType = inputs.itemType;
    }
  }
  configuration {

    parameter List<Item> items required;
    parameter Type itemType required;
  }
}

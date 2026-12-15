MT Count {
  descriptor {
    version "0.5"; usage Template;  implementation Primitive;
  }
  about { summary "Count an ordered collection; itemType closes the input contract at the call site."; }
  outputs { value List<Item> items source parameters.items; value Type itemType source parameters.itemType; output Integer count; }
  steps {
    operation collectionCount;
  }
  parameters {

    parameter List<Item> items required;
    parameter Type itemType required;
  }
}

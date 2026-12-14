"""Product knowledge that lives in a model (docs/architecture/MT_KNOWLEDGE_OBJECTS.md).

`parser` reads the `knowledge { }` section of a model or class file into objects, `kinds` declares what kinds exist, and `index` collects the objects of a
project, checks their references and selectors, and says what governs an element (with class inheritance and overrides). The harness tools are in
mtstudio.harness.knowledge_tools. Not related to mtstudio.knowledge, which is the library knowledge graph.
"""

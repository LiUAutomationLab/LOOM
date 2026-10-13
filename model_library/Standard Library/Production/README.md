# Production MT Classes

Recommended structure:

```text
02Conveyors/
03Robots/
04Processes/
```

Learning examples live in `User Library/Examples/Production`.

Production classes describe resources, stations, operations, material flow, capability limits, and production interfaces. They may consume approved product geometry or engineering properties but do not modify the product model implicitly. Any manufacturing-driven design change is proposed as a normal design revision.

In this MT-only runtime, equipment classes and `implementation mock` examples are descriptive definitions. No robot controller, conveyor simulation, or manufacturing adapter is executed. Resource counts and other request parameters are forwarded explicitly in the example declarations.


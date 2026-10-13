# Examples project

The thirteen learning examples previously stored under the Standard Library's
example folders now belong to this user project. Shared construction methods,
interfaces, and physical component definitions remain in Standard Library.

Namespaces include `Examples.Geometry.PointAndLine.PointLineExample` and
`Examples.Engineering.Aircraft.Aircraft`. Analysis, optimization, and production
examples reference the project-local engineering examples using the updated names.

The knowledge index treats this as one project scope. Other user projects cannot
bind to these project-specific examples through the scoped knowledge APIs.
The three legacy geometry profile/solid examples remain definition-only pending
their CAD/backend support, as recorded in the Standard Library audit.
